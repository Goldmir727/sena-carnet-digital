import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from core.database import get_db
from core.security import get_current_user
from main import app
from modules.qr.qr_service import QRService


@pytest.mark.parametrize('group', [None, 7])
def test_recovery_returns_original_token_and_expiry_without_writes(group):
    db = AsyncMock()
    row = {'sesion_id': 9, 'grupo_id': 7, 'qr_token': 'original',
           'expires_at': datetime(2030, 1, 1, tzinfo=timezone.utc),
           'grupo': '3171944', 'docente': 'Docente Prueba'}
    result = MagicMock()
    result.mappings.return_value.first.return_value = row
    db.execute.return_value = result
    recovered = asyncio.run(QRService(db).get_active_class_qr(20, group))
    from services.class_attendance import late_token
    assert recovered == {**row, 'expires_at': row['expires_at'].isoformat(), 'late_qr_token': late_token(row['qr_token'])}
    query, params = db.execute.await_args.args
    assert 's.instructor_id = :docente_id' in str(query)
    assert "s.status = 'en_curso'" in str(query)
    assert 's.session_date = CURRENT_DATE' in str(query)
    assert 's.qr_expires_at IS NOT NULL' in str(query)
    assert params == {'docente_id': 20, **({'grupo_id': 7} if group else {})}
    db.commit.assert_not_awaited()
    assert db.execute.await_count == 1


def test_no_active_session_returns_none_without_creating():
    db = AsyncMock()
    result = MagicMock()
    result.mappings.return_value.first.return_value = None
    db.execute.return_value = result
    assert asyncio.run(QRService(db).get_active_class_qr(20)) is None
    db.commit.assert_not_awaited()


@pytest.mark.parametrize('role,status', [('Docente', 200), ('Aprendiz', 403), ('Validador', 403)])
def test_recovery_endpoint_uses_authenticated_teacher(monkeypatch, role, status):
    service = AsyncMock(return_value=None)
    monkeypatch.setattr(QRService, 'get_active_class_qr', service)
    previous = app.dependency_overrides.copy()

    async def database():
        yield None

    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_current_user] = lambda: {'id': 20, 'role_name': role}
    client = TestClient(app)
    try:
        response = client.get('/qr/clase/activo?grupo_id=7')
        assert response.status_code == status
        if status == 200:
            assert response.json() is None
            service.assert_awaited_once_with(20, 7)
        else:
            service.assert_not_awaited()
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
