"""Comprueba datos académicos en el carnet web con API simulada local.

Ejecutar contra npm run preview (4173) tras npm run build. Requiere Playwright.
"""
import base64
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect

base = os.environ.get("CARNET_TEST_URL", "http://127.0.0.1:4173")
assert urlparse(base).hostname in ("localhost", "127.0.0.1")
artifacts = Path(tempfile.gettempdir()) / "opencode"
artifacts.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1280, "height": 1100})
    payload = base64.urlsafe_b64encode(json.dumps({
        "user_id": 41, "sub": "prueba", "role_id": 2, "exp": int(time.time()) + 3600,
    }).encode()).decode().rstrip("=")
    context.add_init_script(f"localStorage.setItem('access_token', 'e30.{payload}.prueba');")
    data = {
        "id": 8, "user_id": 41, "uuid": "prueba", "codigo_qr": "prueba",
        "estado": "Activo", "regional": "Risaralda", "programa_nombre": "ADSO",
        "ficha_numero": "3171944", "centro_nombre": "Centro de formación",
        "fecha_emision": "2026-11-30", "fecha_vencimiento": "2027-11-30", "rol_nombre": "Docente",
    }

    def intercept(route):
        url = urlparse(route.request.url)
        if url.netloc == urlparse(base).netloc and not url.path.startswith("/api/"):
            route.continue_()
            return
        headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"}
        path = url.path.removeprefix("/api")
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={**headers, "Access-Control-Allow-Methods": "GET, OPTIONS"})
        elif path == "/carnets/me":
            route.fulfill(json=data, headers=headers)
        elif path == "/users/41":
            route.fulfill(json={"id": 41, "nombres": "Prueba", "apellidos": "Carnet", "email": "test@example.com", "tipo_documento": "CC", "numero_documento": "900001", "tipo_sangre": "O+"}, headers=headers)
        elif path.endswith("/qr"):
            route.fulfill(status=404, json={"detail": "Sin QR de prueba"}, headers=headers)
        else:
            route.fulfill(json=[], headers=headers)

    context.route("**/*", intercept)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/mi-carnet")
    expect(page.get_by_text("Líder de ficha: 3171944", exact=True)).to_be_visible()
    expect(page.get_by_text("Líder de ficha", exact=True)).to_be_visible()
    expect(page.get_by_text("REGIONAL RISARALDA", exact=True)).to_be_visible()
    expect(page.get_by_text("ADSO", exact=True)).to_have_count(0)
    page.screenshot(path=str(artifacts / "carnet-web-datos.png"), full_page=True)

    # Al recuperar otra respuesta no se conserva el dato académico anterior.
    data.update(regional="Caldas", programa_nombre="Programa actualizado", ficha_numero="9990001")
    page.reload()
    expect(page.get_by_text("Líder de ficha: 9990001", exact=True)).to_be_visible()
    expect(page.get_by_text("REGIONAL CALDAS", exact=True)).to_be_visible()
    expect(page.get_by_text("Programa actualizado", exact=True)).to_have_count(0)
    expect(page.get_by_text("Líder de ficha: 3171944", exact=True)).to_have_count(0)

    data.update(
        rol_nombre="Coordinador",
        programa_nombre="Programa no visible",
        ficha_numero="Ficha no visible",
    )
    page.reload()
    expect(page.get_by_text("Centro: Centro de formación", exact=True)).to_be_visible()
    expect(page.get_by_text("Programa no visible", exact=True)).to_have_count(0)
    expect(page.get_by_text("Ficha no visible", exact=True)).to_have_count(0)

    data.update(rol_nombre="Aprendiz", programa_nombre="ADSO", ficha_numero="3171944")
    page.reload()
    expect(page.get_by_text("Ficha: 3171944", exact=True)).to_be_visible()
    expect(page.get_by_text("ADSO", exact=True).first).to_be_visible()
    assert not errors, errors
    browser.close()
    print("OK: carnet de instructor, coordinador y aprendiz (API simulada).")
