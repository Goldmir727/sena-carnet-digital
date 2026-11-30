"""Regresión de docentes en fichas con API simulada, sin tocar producción.

Ejecutar tras npm run build y npm run preview -- --host 127.0.0.1 --port 4173.
Requiere Playwright y Chrome; GRUPOS_TEST_URL permite cambiar el origen local.
"""
import base64
import json
import os
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect


BASE = os.environ.get("GRUPOS_TEST_URL", "http://127.0.0.1:4173")
assert urlparse(BASE).hostname in ("localhost", "127.0.0.1"), "Solo entorno local"

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 1100})
    payload = base64.urlsafe_b64encode(json.dumps({
        "user_id": 1, "sub": "coordinador-prueba", "role_id": 1,
        "exp": int(time.time()) + 3600,
    }).encode()).decode().rstrip("=")
    context.add_init_script(f"localStorage.setItem('access_token', 'e30.{payload}.solo-prueba');")
    teacher = {"id": 20, "nombres": "Docente", "apellidos": "Prueba", "email": "docente@example.com", "numero_documento": "999000", "role_id": 2}
    assigned = []
    posts = []
    state = {"fail_read": False, "fail_write": False, "duplicate": False, "fail_remove": False}
    group = {"id": 7, "nombre": "3171944", "created_at": "2026-11-30T00:00:00Z"}

    def mock(route):
        request = route.request
        path = urlparse(request.url).path.removeprefix("/api")
        headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "GET, POST, OPTIONS"}
        if request.method == "OPTIONS":
            route.fulfill(status=204, headers=headers)
            return
        status, data = 200, []
        if path == "/grupos/":
            data = [group]
        elif path == "/users/":
            data = [teacher]
        elif path == "/grupos/7/docentes":
            if request.method == "POST":
                posts.append(request.post_data_json)
                if state["fail_write"]:
                    status, data = 500, {"detail": "No se pudo guardar la asignación"}
                else:
                    assert request.post_data_json == {"user_ids": [20]}
                    assigned[:] = [teacher]
                    data = {"agregados": 0 if state["duplicate"] else 1, "omitidos_duplicados": 1 if state["duplicate"] else 0}
            elif state["fail_read"]:
                status, data = 500, {"detail": "No se pudieron consultar los docentes"}
            else:
                data = assigned
        elif path == "/grupos/7/docentes/20":
            if state["fail_remove"]:
                status, data = 409, {"detail": "No se puede quitar al docente porque tiene asistencias registradas en este grupo."}
            else:
                assigned.clear()
                data = {"detail": "Docente removido correctamente."}
        route.fulfill(status=status, json=data, headers=headers)

    # Solo los recursos de la web local salen a red; cualquier API se simula.
    def dispatch(route):
        url = urlparse(route.request.url)
        if url.netloc == urlparse(BASE).netloc and not url.path.startswith("/api/"):
            route.continue_()
        else:
            mock(route)

    context.route("**/*", dispatch)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("requestfailed", lambda req: print("Petición fallida:", req.url, req.failure))

    def open_add():
        page.goto(BASE + "/grupos")
        try:
            page.get_by_role("button", name="Más opciones").click()
        except Exception:
            print("URL:", page.url, "Errores:", errors, "Página:", page.locator("body").inner_text())
            raise
        page.get_by_role("button", name="Añadir docentes", exact=True).click()
        return page.get_by_role("dialog")

    # Guardar y comprobar que se consulta la lista actualizada, no detail.docentes.
    dialog = open_add()
    dialog.get_by_role("checkbox").check()
    dialog.get_by_role("button", name="Asignar (1)", exact=True).click()
    expect(page.get_by_text("1 docente(s) asignado(s)", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Integrantes · 3171944")).to_be_visible()
    expect(page.get_by_role("cell", name="Docente Prueba", exact=True)).to_be_visible()
    page.get_by_role("button", name="Añadir docentes", exact=True).click()
    expect(page.get_by_text("No hay docentes disponibles", exact=True)).to_be_visible()
    expect(page.get_by_role("checkbox")).to_have_count(0)
    assert len(posts) == 1

    # Recarga: la asignación no depende de estado local de la pantalla.
    dialog = open_add()
    expect(dialog.get_by_text("No hay docentes disponibles", exact=True)).to_be_visible()

    # Error de lectura: no presentar todos como disponibles ni permitir asignar.
    assigned.clear()
    state["fail_read"] = True
    dialog = open_add()
    expect(dialog.get_by_text("No se pudieron consultar los docentes", exact=True)).to_be_visible(timeout=15000)
    expect(dialog.get_by_role("checkbox")).to_have_count(0)
    expect(dialog.get_by_role("button", name="Asignar", exact=True)).to_be_disabled()

    # Error de guardado: conservar selección y mostrar el error, sin falso éxito.
    state.update(fail_read=False, fail_write=True)
    dialog = open_add()
    dialog.get_by_role("checkbox").check()
    dialog.get_by_role("button", name="Asignar (1)", exact=True).click()
    expect(page.get_by_text("No se pudo guardar la asignación", exact=True)).to_be_visible()
    expect(dialog.get_by_role("checkbox")).to_be_checked()
    assert assigned == []

    # Otra sesión pudo asignarlo mientras el selector estaba abierto.
    state.update(fail_write=False, duplicate=True)
    dialog.get_by_role("button", name="Asignar (1)", exact=True).click()
    expect(page.get_by_text("Sin cambios: los docentes ya estaban asignados", exact=True)).to_be_visible()
    expect(page.get_by_role("cell", name="Docente Prueba", exact=True)).to_be_visible()

    # Quitar un docente ingresado por error y volver a asignarlo.
    page.get_by_role("button", name="Quitar docente del grupo").click()
    expect(page.get_by_text("Docente retirado del grupo", exact=True)).to_be_visible()
    expect(page.get_by_role("cell", name="Docente Prueba", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Añadir docentes", exact=True).click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("checkbox")).to_have_count(1)
    dialog.get_by_role("checkbox").check()
    dialog.get_by_role("button", name="Asignar (1)", exact=True).click()
    expect(page.get_by_role("cell", name="Docente Prueba", exact=True)).to_be_visible()

    # Si el docente ya tiene asistencias, se conserva el historial y se informa.
    state["fail_remove"] = True
    page.get_by_role("button", name="Quitar docente del grupo").click()
    expect(page.get_by_text("No se puede quitar al docente porque tiene asistencias registradas en este grupo.", exact=True)).to_be_visible()
    expect(page.get_by_role("cell", name="Docente Prueba", exact=True)).to_be_visible()

    state["fail_remove"] = False
    page.get_by_role("button", name="Quitar docente del grupo").click()
    expect(page.get_by_text("Docente retirado del grupo", exact=True)).to_be_visible()
    expect(page.get_by_role("cell", name="Docente Prueba", exact=True)).to_have_count(0)

    assert not errors, errors
    browser.close()
    print("OK: asignación, integrantes, exclusión, recarga, errores, duplicados y retiro de docentes (API simulada).")
