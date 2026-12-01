"""Prueba de cierre y excusa en navegador, API simulada exclusivamente local."""
import base64
import json
import os
import time
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

base = os.environ.get('QR_TEST_URL', 'http://127.0.0.1:4173')
assert urlparse(base).hostname in ('localhost', '127.0.0.1')
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page()
    page.on('dialog', lambda dialog: dialog.accept())
    payload = base64.urlsafe_b64encode(json.dumps({'user_id': 20, 'sub': 'test', 'role_id': 2, 'exp': int(time.time()) + 3600}).encode()).decode().rstrip('=')
    page.add_init_script(f"localStorage.setItem('access_token','e30.{payload}.test')")
    session = {'id': 9, 'ficha_number': '3171944', 'session_date': '2026-12-01', 'status': 'en_curso'}
    rows = []
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))

    def route(r):
        url = urlparse(r.request.url)
        if url.netloc == urlparse(base).netloc and not url.path.startswith('/api/'):
            r.continue_()
            return
        headers = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': 'GET,PUT,OPTIONS'}
        path = url.path.removeprefix('/api')
        data = []
        if r.request.method == 'OPTIONS':
            r.fulfill(status=204, headers=headers)
            return
        if path == '/sesiones/':
            data = [session]
        elif path == '/sesiones/9/asistencias':
            data = {'registros': rows}
        elif path == '/sesiones/9':
            assert r.request.post_data_json == {'status': 'realizada'}
            session['status'] = 'realizada'
            rows.append({'id': 1, 'user_id': 30, 'name': 'Aprendiz', 'last_name': 'Prueba', 'estado': 'ausente'})
            data = session
        elif path.endswith('/excusa'):
            assert r.request.post_data_json == {'motivo': 'Cita médica'}
            rows[0].update(estado='justificada', excusa='Cita médica')
            data = {'detail': 'Registrada'}
        r.fulfill(json=data, headers=headers)

    page.route('**/*', route)
    page.goto(base + '/asistencia')
    page.get_by_role('button', name='Sesiones y excusas', exact=True).click()
    page.get_by_label('Sesión', exact=True).select_option('9')
    page.get_by_role('button', name='Cerrar sesión y registrar inasistencias').click()
    expect(page.get_by_role('cell', name='Inasistencia sin excusa', exact=True)).to_be_visible()
    page.get_by_role('button', name='Registrar excusa', exact=True).click()
    page.get_by_label('Motivo de la excusa de Aprendiz').fill('Cita médica')
    page.get_by_role('button', name='Guardar excusa').click()
    expect(page.get_by_role('cell', name='Inasistencia con excusa', exact=True)).to_be_visible()
    expect(page.get_by_role('cell', name='Cita médica', exact=True)).to_be_visible()
    assert not errors, errors
    browser.close()
    print('OK: cierre, inasistencia y registro de excusa (API simulada).')
