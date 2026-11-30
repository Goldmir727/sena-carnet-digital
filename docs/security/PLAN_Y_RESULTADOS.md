# Seguridad: resultados locales y plan de pruebas

Fecha: 25/11/2026. Alcance: código del workspace, pruebas ASGI locales y auditoría de dependencias. No es una certificación del despliegue ni un pentest completo.

## 1. Qué se ejecutó

```powershell
.\venv\Scripts\python.exe tests/run_security.py --junitxml=docs/security/evidence/local-tests.xml
# Desde frontend:
npm audit --omit=dev --json
# Con pip-audit instalado en un entorno de herramientas separado:
python -m pip_audit -r requirements.txt --format json
```

Resultado final de pytest: **58 aprobadas, 3 xfail estrictos** (61 casos). Incluye las pruebas existentes de autenticación/OpenAPI y noindex. Los tres xfail son incumplimientos conocidos, NO aprobaciones: se verifica el resultado seguro deseado y se marca como fallo conocido. Si se corrige el control, XPASS hace fallar la suite para exigir actualizar la clasificación.

Archivos de evidencia:

- `evidence/local-tests.xml`: casos y resultados; JUnit representa los xfail como skipped, pero sus razones identifican SEC-01/02/03.
- `evidence/frontend-audit.json`: respuesta de npm audit.
- `evidence/backend-audit.json`: respuesta de pip-audit.
- `tests/test_security_boundaries.py` (desde la raíz del repositorio): pruebas reproducibles.

El lanzador utiliza secretos ficticios independientes y deshabilita dotenv. No ejecuta lifespan, correo ni Redis. La dependencia de BD se sustituye y rechaza consultas inesperadas. Los archivos usados por las pruebas se escriben en directorios temporales. La firma y validación JWT, los routers, los permisos y las respuestas HTTP sí ejecutan código real. Los resultados no prueban consultas sobre PostgreSQL ni el comportamiento de Traefik/Nginx.

Controles con evidencia local:

- Rutas seleccionadas rechazan solicitudes anónimas antes de consultar BD, incluso mediante `/api`.
- Rechazo de token mal formado, firmado con otra clave, expirado, sin firma y de tipos refresh/reset/preautenticación como access token.
- El rol obtenido de BD prevalece sobre un claim de Coordinador en el token.
- Rechazo cuando la consulta de usuario activo no devuelve una cuenta (simulado).
- Matriz positiva/negativa de cuatro helpers de autorización frente a los cinco roles.
- Lectura/borrado de perfil o foto ajena y edición de rol/estado propio rechazados para Aprendiz; lectura de foto propia permitida.
- Montaje público de uploads ausente y extensión HTML rechazada en carga de foto.
- CORS permite el origen oficial y rechaza dos orígenes externos, incluido un dominio parecido.
- La búsqueda parametriza el término SQL: comprobación de query y parámetros, no prueba de ejecución PostgreSQL ni análisis de todas las consultas.

## 2. Hallazgos reproducidos

### SEC-01 — Búsqueda general accesible a un Aprendiz

Prioridad propuesta: alta por posible exposición de datos personales; ratificar el alcance funcional autorizado.

`GET /users/search?q=&estado=todos` alcanza el servicio con un Aprendiz. El test sustituye el resultado por una lista vacía: demuestra ausencia de denegación, no extracción real de registros. La revisión de `modules/users/user_service.py:242` confirma una búsqueda general sin filtro de titularidad ni límite; un término vacío genera `ILIKE '%%'`. Selecciona correo, documento y tipo de sangre, entre otros datos. Contrasta con `/users/{id}`, que sí exige titularidad o Coordinador.

Corrección propuesta: fijar roles autorizados, limitar alcance y campos devueltos y paginar. Si Docente necesita buscar aprendices, restringir a sus fichas. Retest: usuario A no puede consultar datos privados de B por búsqueda, ID, exportación ni rutas alias.

### SEC-02 — Archivo que no es imagen aceptado como JPG

Prioridad propuesta: media. `modules/users/user_router.py:321` comprueba extensión y tamaño, pero no decodifica ni verifica la imagen. Un archivo de texto con nombre `fake.jpg` se escribe y obtiene 200 cuando la persistencia se simula. **No demuestra ejecución de código, XSS ni infección del servidor.**

Corrección propuesta: decodificar y recodificar imágenes permitidas, limitar dimensiones/píxeles y bytes antes de procesamiento, descartar metadatos innecesarios y guardar de forma atómica después de validar. Probar archivos truncados, MIME falso, nombres manipulados y límites. Los archivos comprimidos de importación necesitan límites de descompresión separados.

### SEC-03 — JWT firmado sin `exp` aceptado por validación

Prioridad propuesta: endurecimiento medio. `core/security.py:84` verifica expiración cuando existe, pero no exige que el claim exista. La prueba llega a autorización (403) en vez de rechazar autenticación (401). Los emisores actuales sí agregan `exp`; el caso requiere una firma válida, por lo que no demuestra falsificación sin conocer la clave.

Corrección propuesta: exigir claims mínimos apropiados por tipo, con validación de tipos y compatibilidad; probar tokens antiguos, expirados, mal formados y sin claims. Audiencia/emisor requieren definir primero la política y emisión correspondiente.

### Dependencias: alertas, no explotación demostrada

Frontend: npm reporta **5 entradas de paquetes afectadas** (2 altas, 2 moderadas, 1 baja): `brace-expansion`, `dompurify`, `exceljs`, `follow-redirects`, `uuid`. ExcelJS hereda una alerta de uuid; no son cinco exploits independientes. Determinar qué funciones y adaptadores se incluyen y ejecutan en el bundle: una alerta del adaptador Node no equivale automáticamente a vulnerabilidad del navegador. Evitar aceptar un downgrade mayor automático de ExcelJS sin revisar compatibilidad.

Backend: pip-audit reporta **25 registros de avisos en 6 paquetes** de la resolución de requirements: `anyio`, `certifi`, `dnspython`, `pydantic-settings`, `pyjwt`, `urllib3`. La salida contiene identificadores repetidos (p. ej. certifi); no deben interpretarse como 25 CVE únicos. Versiones de corrección sugeridas por la herramienta: anyio 4.14.2, certifi 2026.10.18, dnspython hasta 2.9.2, pydantic-settings 2.14.2, PyJWT hasta 2.15.0 y urllib3 2.8.0. Revisar avisos, compatibilidad y nueva resolución antes de cambiar pins. Esto no confirma las versiones instaladas en producción.

## 3. Qué pendientes del manual pueden cerrarse con pruebas

| Apartados | Evidencia que se puede obtener | Situación |
|---|---|---|
| 3.3, 6, 8: funcionamiento e interfaces | Casos completos por rol, capturas con datos ficticios, errores y resultados | Requiere entorno operativo y cuentas; las pruebas locales actuales no sustituyen E2E |
| 4.4 y 5.1: seguridad y permisos | Matriz rol × recurso × operación, JWT, IDOR, carga, límites | Parcialmente comprobado localmente; tres defectos abiertos |
| 4.3 y 7: BD y diccionario | Migrar BD vacía, comparar catálogo, claves, índices, restricciones y defaults | Pendiente; Docker instalado, pero daemon local inaccesible |
| 4.5: correo | Entrega real, caducidad, reenvío, bloqueo y uso único | Requiere SMTP de pruebas y bandeja de recepción |
| 1 y 3: rendimiento/capacidad | Latencia p50/p95/p99, tasa de errores, concurrencia y consumo | Pruebas de carga en staging; no afirmar capacidad por contar usuarios |
| 9.1: recuperación | Restaurar BD y uploads en destino independiente y medir pérdida/tiempo | Pendiente; necesita respaldo y almacenamiento reales |
| 9.2–9.3: operación | Trazas sin secretos, alertas, diagnóstico y recuperación ensayada | Requiere configuración del despliegue y ejercicio controlado |

**No se resuelve solo con tests:** aprobación de objetivos, política de datos, responsables, retención, aceptación de permisos, aprobación de RPO/RTO y actualización de diagramas. Las pruebas miden si una política se cumple, no deciden cuál debe ser.

## 4. Plan de frontend y DevTools

Entorno: build de producción servido por Nginx y API de staging, con datos ficticios; pruebas automatizadas de navegador y revisión manual de Network/Application/Sources/Security. Cada caso debe registrar estado HTTP y resultado persistido, no solo apariencia de pantalla.

| ID / prioridad | Prueba | Criterio de aceptación |
|---|---|---|
| FE-01 / alta | Modificar `sena_user`, role_id y permisos locales; abrir URL administrativa directamente | Puede alterarse la UI local, pero la API niega lectura/escritura no autorizada |
| FE-02 / alta | Repetir solicitudes desde Network cambiando ID de usuario, carnet, ficha, sesión o evento | 403/404 según contrato y ninguna modificación de recursos ajenos |
| FE-03 / alta | Quitar validaciones HTML y enviar campos extra, rol/estado, valores fuera de rango | Validación y autorización en servidor; no basta `disabled`, `hidden` o `required` |
| FE-04 / alta | Introducir marcadores XSS inocuos en nombres, búsquedas y mensajes, luego consultar tablas/carnets/exportaciones | Se muestran como datos, sin ejecutar eventos/scripts ni generar URLs ejecutables; cubrir XSS almacenada y reflejada |
| FE-05 / alta | Expirar sesión, cerrar sesión, reabrir pestaña, usar Atrás y simultanear pestañas/renovaciones | No mostrar datos privados antiguos ni entrar en bucles de refresh; política de revocación explícita |
| FE-06 / alta | Revisar localStorage, bundle, sourcemaps, consola y respuestas de red | Sin claves de firma, credenciales SMTP/BD ni campos personales innecesarios; tokens nunca en URL/logs |
| FE-07 / media | Revisar CSP, frame-ancestors/X-Frame-Options, nosniff, HSTS, caché y certificado en respuestas efectivas | Cabeceras coherentes en rutas HTML/errores; HTTPS válido; datos privados no cacheados indebidamente |
| FE-08 / media | Exportar entradas que empiezan con `=`, `+`, `-`, `@` a formatos tabulares | No producir fórmulas activas a partir de texto no confiable; comprobar Excel/CSV realmente utilizados |
| FE-09 / media | Aislar dependencias alertadas y verificar funciones alcanzables; probar exportaciones tras actualizar | Sin avisos aplicables pendientes sin decisión documentada; sin romper PDF/XLSX |

**DevTools no es una vulnerabilidad:** el propietario del navegador siempre puede inspeccionar JS, leer su almacenamiento y alterar sus peticiones. No se debe intentar proteger el sistema deshabilitando F12. El defecto aparece si el servidor confía en ese estado manipulable o devuelve información que no corresponde a la cuenta.

Los tokens web están en localStorage (`frontend/src/utils/session.js`): son legibles por JS del mismo origen y por el usuario de ese navegador. Eso no es una intrusión por sí mismo, pero una XSS podría robarlos. Valorar cookies HttpOnly/Secure/SameSite junto con CSRF, o una estrategia de almacenamiento/lifetime explícita. Decodificar JWT en frontend no valida su firma y solo debe usarse para presentación.

Estado de esta fase: auditoría npm y revisión de código ejecutadas; no se ejecutó todavía esta matriz E2E en navegador. La búsqueda textual de sinks HTML peligrosos no arrojó coincidencias en `frontend/src`, pero no descarta XSS en dependencias, URLs ni otras rutas de renderizado.

## 5. Plan de FastAPI

| ID / prioridad | Prueba | Criterio de aceptación |
|---|---|---|
| API-01 / alta | Matriz completa de los cinco roles, cuenta suspendida y anónimo para cada endpoint/método y alias `/api` | Autorización uniforme, sin depender del menú; casos permitidos también funcionan |
| API-02 / alta | IDOR y asignación: dos aprendices, dos docentes y fichas/sesiones/carnets distintos | Titularidad y asignación verificadas también en exportaciones, QR e historial |
| API-03 / alta | JWT alterado, tipo equivocado, sin claims, rol obsoleto, usuario desactivado y refresh reutilizado | Rechazo conforme a política; documentar que hoy no hay rotación/revocación general al logout |
| API-04 / alta | Login, 2FA y recuperación: errores, vencimiento, reenvío, reutilización y solicitudes simultáneas | Código/token de recuperación de uso único; límites efectivos; no emitir sesión antes de 2FA |
| API-05 / alta | Rate limiting con Redis, varios workers, fallback y cabeceras X-Forwarded-For falsas | No evadir límites cambiando cabeceras del cliente; IP solo de proxies confiables; SMTP no inundable |
| API-06 / alta | QR alterado, expirado, de otra clase, evento cerrado y escaneos simultáneos | Rechazar lo inválido y evitar duplicados/reutilización según política; transacciones consistentes |
| API-07 / alta | SQLi en login, búsqueda, filtros y reportes; asignación masiva de campos | Datos siempre parametrizados, campos permitidos explícitos, sin lecturas/escrituras no autorizadas |
| API-08 / alta | Fotos y XLSX: MIME/extensión falsos, tamaño, dimensiones, archivos truncados y descompresión | Rechazo temprano con consumo acotado; sin escritura parcial ni cambios parciales de importación |
| API-09 / media | CORS desde orígenes permitidos/externos, 401/403/422/500 | Respuestas comprensibles, sin stacktrace/secretos; CORS nunca tratado como autenticación |
| API-10 / media | Caída de BD/Redis/SMTP, reintentos y cancelación de peticiones | Fallo controlado, sin éxito ficticio ni duplicación de operaciones; health refleja su alcance real |

Pruebas HTTP actuales cubren una parte de API-01/02/03/07/08/09. No prueban límites distribuidos, carreras, correo ni todos los módulos. Para antiabuso, usar límites bajos en staging en vez de bombardear producción.

## 6. Plan de PostgreSQL e infraestructura de datos

Preparar PostgreSQL desechable de la versión objetivo y ejecutar Alembic desde cero; después probar una copia anonimizada. Mantener separadas las credenciales del migrador y las de runtime. No sustituir PostgreSQL por SQLite para certificar SQL, restricciones o concurrencia.

| ID / prioridad | Prueba | Criterio de aceptación |
|---|---|---|
| DB-01 / alta | `alembic upgrade head` en base vacía y consultas reales de usuarios/eventos | Esquema completo; resolver discrepancia `users.blood_type`; no usar stamp para ocultar DDL faltante |
| DB-02 / alta | Comparar columnas, PK/FK/UNIQUE/NULL/defaults/índices y alembic_version con diccionario | Diferencias documentadas y migradas; sin asumir que defaults Python son defaults del servidor |
| DB-03 / alta | Intentar DDL, crear roles y leer tablas ajenas con cuenta runtime | Privilegio mínimo acorde a funciones; migraciones con cuenta separada; no superusuario sin justificación |
| DB-04 / alta | Conexión externa, reglas de red, TLS y verificación de hostname/CA | Acceso solo desde orígenes previstos; rechazo de identidad inválida según configuración adoptada |
| DB-05 / alta | Inserciones inválidas y duplicados concurrentes de matrícula/asistencia/reset | Restricciones o lógica transaccional aseguran invariantes; rollback completo |
| DB-06 / alta | Restaurar dump y uploads cifrados en destino nuevo | Integridad, relaciones y funciones verificadas; medir RTO y antigüedad de datos para RPO |
| DB-07 / media | Logs, backups, archivos de configuración y roles | Sin contraseñas/tokens en evidencia; claves de cifrado custodiadas separadamente; acceso restringido |
| DB-08 / media | Saturación controlada de pool, bloqueos y timeouts | Recursos acotados, transacciones liberadas y recuperación sin corrupción |

Bloqueo actual de ejecución: el daemon Docker local no responde (`dockerDesktopLinuxEngine` no disponible); no se dispone aquí de acceso administrativo a Aiven/VPS. Se puede avanzar con BD desechable al habilitar Docker; para certificar producción hacen falta parámetros y evidencias del entorno real, sin publicar contraseñas.

## 7. Orden de ejecución y cierre

1. Corregir SEC-01, SEC-02 y SEC-03, revisar avisos de dependencias y repetir sus pruebas. No se corrigió lógica productiva en esta tarea.
2. Habilitar PostgreSQL/Redis de pruebas, migrar y sembrar cinco roles, dos identidades de cada rol con recursos distintos y una cuenta suspendida; SMTP de pruebas.
3. Ejecutar integración API/BD y E2E navegador; capturar evidencia con datos ficticios. Verificar primero el incidente DNS si se usa el despliegue actual.
4. Ejecutar concurrencia/carga controladas y restauración, medir resultados y acordar aceptación.
5. Incorporar resultados a 3.3, 4.3–4.5, 5.1 y 9 del manual conservando su índice. El Word no se modificó durante esta fase.

Cada evidencia debe indicar commit/estado local, versiones, entorno, rol, datos preparados, pasos, resultado esperado/observado y fecha. Un caso se cierra con retest y efecto persistido verificado. Las capturas/HAR deben eliminar Authorization, cookies, códigos y datos personales antes de compartirse.

El informe histórico `SECURITY_AUDIT_P0P1P2.md` mezcla estados anteriores y recomendaciones; no usarlo como prueba de que esas condiciones siguen presentes o fueron corregidas en producción.
