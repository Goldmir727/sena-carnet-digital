"""Regresión local del QR al salir/volver/recargar; API simulada."""
import base64
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

base = os.environ.get('QR_TEST_URL', 'http://127.0.0.1:4173')
assert urlparse(base).hostname in ('localhost', '127.0.0.1')
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    context = browser.new_context()
    encoded = base64.urlsafe_b64encode(json.dumps({'user_id': 20, 'sub': 'docente', 'role_id': 2, 'exp': int(time.time()) + 3600}).encode()).decode().rstrip('=')
    context.add_init_script(f"localStorage.setItem('access_token', 'e30.{encoded}.test');")
    state = {'active': None, 'posts': 0, 'failure': False}
    qr = {'sesion_id': 9, 'grupo_id': 7, 'grupo': '3171944', 'docente': 'Docente Prueba',
          'qr_token': 'QR-ORIGINAL', 'late_qr_token': 'QR-TARDE', 'expires_at': datetime.fromtimestamp(time.time() + 600, timezone.utc).isoformat()}
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWqkAAAAASUVORK5CYII=')

    def route_request(route):
        url = urlparse(route.request.url)
        if url.netloc == urlparse(base).netloc and not url.path.startswith('/api/'):
            route.continue_()
            return
        path = url.path.removeprefix('/api')
        headers = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'}
        if route.request.method == 'OPTIONS':
            route.fulfill(status=204, headers={**headers, 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS'})
        elif path == '/grupos/mis-grupos':
            route.fulfill(json=[{'id': 7, 'nombre': '3171944'}], headers=headers)
        elif path == '/qr/clase/activo':
            route.fulfill(status=500 if state['failure'] else 200, json=state['active'], headers=headers)
        elif path == '/qr/clase':
            state['posts'] += 1
            assert route.request.post_data_json == {'grupo_id': 7}
            state['active'] = qr.copy()
            route.fulfill(json=qr, headers=headers)
        elif path.endswith('/image'):
            route.fulfill(body=png, content_type='image/png', headers=headers)
        else:
            route.fulfill(status=404, json={'detail': 'Sin fixture'}, headers=headers)

    context.route('**/*', route_request)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(base + '/qr-clase')
    page.get_by_role('button', name='Generar QR de clase', exact=True).click()
    expect(page.get_by_text('QR-ORIGINAL', exact=True)).to_be_visible()
    expect(page.get_by_role('img', name='QR de clase', exact=True)).to_be_visible()
    expiry = state['active']['expires_at']
    page.goto(base + '/guia')
    page.goto(base + '/qr-clase')
    expect(page.get_by_text('QR-ORIGINAL', exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_role('img', name='QR de clase', exact=True)).to_be_visible()
    assert state['posts'] == 1
    assert state['active']['expires_at'] == expiry

    # Avanzar el reloj de la página: cambia de QR sin crear otra sesión.
    page.clock.install()
    page.clock.fast_forward(601000)
    expect(page.get_by_text('QR-TARDE', exact=True)).to_be_visible()
    expect(page.get_by_text('Llegadas tarde · hasta el cierre', exact=True)).to_be_visible()
    expect(page.get_by_role('img', name='QR de clase', exact=True)).to_be_visible()
    assert state['posts'] == 1

    state['active'] = None  # Servidor excluye sesiones cerradas/vencidas.
    page.reload()
    expect(page.get_by_role('button', name='Generar QR de clase', exact=True)).to_be_visible()
    expect(page.get_by_text('QR-ORIGINAL', exact=True)).to_have_count(0)
    assert state['posts'] == 1
    state['failure'] = True
    page.reload()
    expect(page.get_by_text('No se pudo recuperar el QR vigente', exact=True)).to_be_visible(timeout=15000)
    assert state['posts'] == 1
    assert not errors, errors
    browser.close()
    print('OK: mismo QR al volver/recargar; sin renovación de vigencia ni creación por error.')
