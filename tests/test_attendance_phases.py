import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from services.class_attendance import attendance_status, late_token
from services.qr_service import decode_qr_payload
from modules.attendance.asistencia_service import AsistenciaService
from modules.attendance.attendance_service import AttendanceService
from modules.sesiones.sesion_service import SesionService
from modules.sesiones.sesion_schema import SesionUpdate


def result(row):
    r = MagicMock()
    r.first.return_value = row
    r.mappings.return_value.first.return_value = row
    return r


def test_phase_boundary_and_no_late_expiration():
    deadline = datetime(2026, 12, 1, 12, 15, tzinfo=timezone.utc)
    assert attendance_status(deadline, False, deadline - timedelta(microseconds=1)) == 'presente'
    assert attendance_status(deadline, True, deadline) == 'tarde'
    assert attendance_status(deadline, True, deadline + timedelta(days=3)) == 'tarde'
    for late, now in [(False, deadline), (True, deadline - timedelta(seconds=1))]:
        with pytest.raises(HTTPException):
            attendance_status(deadline, late, now)


def test_late_token_is_signed_and_stable():
    token = late_token('initial-token')
    assert token == late_token('initial-token')
    assert decode_qr_payload(token)['original'] == 'initial-token'
    assert decode_qr_payload(token + 'x') is None


@pytest.mark.parametrize('closed,duplicate', [(False, False), (True, False), (False, True)])
def test_late_scan_same_session_and_closed_or_duplicate_rejected(monkeypatch, closed, duplicate):
    db = AsyncMock()
    deadline = datetime.now(timezone.utc) - timedelta(hours=1)
    db.execute.side_effect = [result({'id': 9, 'ficha_id': 7, 'instructor_id': 20, 'qr_expires_at': deadline,
                                    'status': 'realizada' if closed else 'en_curso'}),
                              result(1), result(1 if duplicate else None),
                              result({'id': 1, 'user_id': 30, 'session_id': 9, 'time': deadline})]
    monkeypatch.setattr('modules.attendance.asistencia_service.cache_delete', AsyncMock())
    call = AsistenciaService(db).escanear(30, late_token('original'), 'Aprendiz')
    if closed or duplicate:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(call)
        assert exc.value.status_code == (400 if closed else 409)
        db.commit.assert_not_awaited()
    else:
        response = asyncio.run(call)
        assert response['estado'] == 'tarde'
        assert db.execute.await_args.args[1]['status'] == 'tarde'
        assert db.execute.await_args.args[1]['s'] == 9
        db.commit.assert_awaited_once()
    assert 'FOR UPDATE' in str(db.execute.await_args_list[0].args[0])


def test_closure_inserts_only_missing_students_and_preserves_records(monkeypatch):
    db = AsyncMock()
    service = SesionService(db)
    service._soy_dueno_o_coordinador = AsyncMock(return_value={'status': 'en_curso', 'ficha_id': 7})
    service.get_by_id = AsyncMock(return_value={'status': 'realizada'})
    monkeypatch.setattr('modules.sesiones.sesion_service.cache_delete', AsyncMock())
    asyncio.run(service.update(9, SesionUpdate(status='realizada'), 20, 'Docente'))
    query, params = db.execute.await_args_list[1].args
    assert 'NOT EXISTS' in str(query)
    assert "'ausente'" in str(query)
    assert "m.status = 'activa'" in str(query)
    assert params == {'id': 9, 'f': 7}
    db.commit.assert_awaited_once()


@pytest.mark.parametrize('found', [True, False])
def test_excuse_only_changes_existing_absence(monkeypatch, found):
    db = AsyncMock()
    db.execute.return_value = result(1 if found else None)
    service = SesionService(db)
    service._sesion_visible = AsyncMock(return_value={'status': 'realizada'})
    monkeypatch.setattr('modules.sesiones.sesion_service.cache_delete', AsyncMock())
    call = service.justificar(9, 30, 'Cita médica', 20, 'Docente')
    if found:
        asyncio.run(call)
        db.commit.assert_awaited_once()
    else:
        with pytest.raises(HTTPException):
            asyncio.run(call)
        db.commit.assert_not_awaited()
    assert "status IN ('ausente', 'justificada')" in str(db.execute.await_args.args[0])


def test_docente_asignado_a_la_ficha_puede_justificar(monkeypatch):
    db = AsyncMock()
    db.execute.side_effect = [
        result({'id': 9, 'ficha_id': 7, 'instructor_id': 99, 'status': 'realizada'}),
        result(1),
        result(1),
    ]
    service = SesionService(db)
    monkeypatch.setattr('modules.sesiones.sesion_service.cache_delete', AsyncMock())

    asyncio.run(service.justificar(9, 30, 'Cita médica', 20, 'Docente'))

    assert db.execute.await_args_list[0].args[1] == {'id': 9}
    assert db.execute.await_args_list[1].args[1] == {'g': 7, 'd': 20}
    db.commit.assert_awaited_once()


def test_docente_ajeno_a_la_ficha_no_puede_justificar():
    db = AsyncMock()
    db.execute.side_effect = [
        result({'id': 9, 'ficha_id': 7, 'instructor_id': 99, 'status': 'realizada'}),
        result(None),
    ]
    service = SesionService(db)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.justificar(9, 30, 'Cita médica', 20, 'Docente'))

    assert exc.value.status_code == 403
    db.commit.assert_not_awaited()


def test_docente_lista_las_sesiones_de_sus_fichas():
    db = AsyncMock()
    res = MagicMock()
    res.mappings.return_value.all.return_value = []
    db.execute.return_value = res

    asyncio.run(SesionService(db).listar(None, 20, 'Docente'))

    query = str(db.execute.await_args.args[0])
    assert 'SELECT s2.ficha_id FROM sesiones s2 WHERE s2.instructor_id = :me' in query


def test_reclosing_session_does_not_add_absences(monkeypatch):
    db = AsyncMock()
    service = SesionService(db)
    service._soy_dueno_o_coordinador = AsyncMock(return_value={'status': 'realizada', 'ficha_id': 7})
    service.get_by_id = AsyncMock(return_value={'status': 'realizada'})
    monkeypatch.setattr('modules.sesiones.sesion_service.cache_delete', AsyncMock())
    asyncio.run(service.update(9, SesionUpdate(status='realizada'), 20, 'Docente'))
    assert not any("'ausente'" in str(call.args[0]) for call in db.execute.await_args_list)


def test_absence_query_uses_explicit_closed_session_records():
    db = AsyncMock()
    res = MagicMock()
    res.mappings.return_value.all.return_value = []
    db.execute.return_value = res
    asyncio.run(AttendanceService(db).get_absences())
    query = str(db.execute.await_args.args[0])
    assert 'JOIN asistencias' in query
    assert "s.status = 'realizada'" in query
    assert "a.status IN ('ausente', 'justificada')" in query


def test_group_records_filter_by_session_date():
    db = AsyncMock()
    res = MagicMock()
    res.mappings.return_value.all.return_value = []
    db.execute.return_value = res
    asyncio.run(AsistenciaService(db).por_grupo(7, '2026-12-01'))
    assert 's.session_date = :f' in str(db.execute.await_args.args[0])
