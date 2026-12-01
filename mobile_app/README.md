# mobile_app

A new Flutter project.

Consulta el [Manual de usuario de la aplicación móvil](MANUAL_USUARIO.md) para conocer las funciones disponibles y sus pasos de uso.

## API

The Android emulator uses `http://10.0.2.2:8000` by default. For a physical device,
set the API host to the computer's LAN address:

```powershell
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000
```

The debug Android build allows HTTP for local development. Use an HTTPS URL for
release builds; never expose the development API over an untrusted network.

## Eventos

Los coordinadores pueden crear QRs de eventos desde la pestaña **Eventos**,
reutilizando nombres anteriores o escribiendo uno nuevo. El QR admite
asistencias de usuarios de cualquier centro durante 24 horas, o hasta que el
coordinador cierre el evento. Los usuarios registran su asistencia desde la
pestaña **Asistencia**.

Antes de ejecutar el backend con esta versión, aplica la migración nueva:

```powershell
alembic upgrade head
```

## Validador

Las cuentas con rol **Validador**, creadas desde el panel web por coordinación,
inician sesión normalmente. En la aplicación móvil solo tienen disponible el
escáner de carnets; no se muestran las secciones de perfil ni historial. Cada
validación permitida registra el ingreso en `asistencias`, y los usuarios
consultan esos ingresos junto con las asistencias de clase y eventos en su
historial, que permite filtrar por fechas. Esta función reutiliza las columnas
existentes y no requiere una migración nueva.

## Getting Started

This project is a starting point for a Flutter application.

A few resources to get you started if this is your first Flutter project:

- [Learn Flutter](https://docs.flutter.dev/get-started/learn-flutter)
- [Write your first Flutter app](https://docs.flutter.dev/get-started/codelab)
- [Flutter learning resources](https://docs.flutter.dev/reference/learning-resources)

For help getting started with Flutter development, view the
[online documentation](https://docs.flutter.dev/), which offers tutorials,
samples, guidance on mobile development, and a full API reference.
