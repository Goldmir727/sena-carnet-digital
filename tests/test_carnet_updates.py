"""Regresiones de emisión y caché, sin conexiones reales a BD/Redis."""
import asyncio
from datetime import date, timedelta
from fnmatch import fnmatch
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import Workbook

from core.config import settings
from modules.carnet import carnet_service
from modules.centros.centro_service import invalidate_centro_cache
from modules.grupos.grupo_service import invalidate_grupo_cache
from modules.users import user_service
from modules.users.user_schema import UserCreate
from modules.programas.programa_service import ProgramaService
from services.qr_service import verify_qr_token


def result(row=None, rows=None):
    value = MagicMock()
    value.mappings.return_value.first.return_value = row
    value.mappings.return_value.all.return_value = rows or []
    return value


def service_for_creation():
    db = AsyncMock()
    db.execute.side_effect = [result({"id": 41}), result()]
    service = user_service.UserService(db)
    for method in ("_username_exists", "_email_exists", "_document_exists"):
        setattr(service, method, AsyncMock(return_value=False))
    service._role_exists = AsyncMock(return_value=True)
    return service, db


@pytest.mark.parametrize("role_id", [1, 2, 3, 4, 5])
def test_user_and_carnet_created_for_every_role_in_one_transaction(monkeypatch, role_id):
    service, db = service_for_creation()
    invalidate = AsyncMock()
    monkeypatch.setattr(user_service, "_invalidate_user_caches", invalidate)
    monkeypatch.setattr(user_service, "hash_password", lambda _: "hash-de-prueba")
    user = UserCreate(username="prueba", email="test@example.com", password="prueba123", role_id=role_id)

    async def commit():
        assert db.execute.await_count == 2, "No confirmar antes de insertar el carnet"

    db.commit.side_effect = commit
    assert asyncio.run(service.create_user(user)) == {"id": 41}
    query, params = db.execute.await_args_list[1].args
    assert "INSERT INTO carnets" in str(query)
    assert params["u"] == 41
    assert params["i"] == date.today()
    assert params["e"] == date.today() + timedelta(days=settings.CARNET_DURATION_DAYS)
    assert verify_qr_token(params["q"]) is not None
    db.commit.assert_awaited_once()
    db.rollback.assert_not_awaited()
    invalidate.assert_awaited_once_with(41)


def test_carnet_failure_rolls_back_user_and_reports_error(monkeypatch):
    service, db = service_for_creation()
    db.execute.side_effect = [result({"id": 41}), RuntimeError("fallo de inserción")]
    monkeypatch.setattr(user_service, "hash_password", lambda _: "hash-de-prueba")
    invalidate = AsyncMock()
    monkeypatch.setattr(user_service, "_invalidate_user_caches", invalidate)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.create_user(UserCreate(username="prueba", email="test@example.com", password="prueba123", role_id=3)))
    assert exc.value.status_code == 500
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()
    invalidate.assert_not_awaited()


@pytest.mark.parametrize("fail", [False, True])
def test_excel_creates_carnet_inside_row_savepoint(monkeypatch, fail):
    db = AsyncMock()
    savepoint = MagicMock()
    savepoint.__aenter__ = AsyncMock()
    savepoint.__aexit__ = AsyncMock(return_value=False)
    db.begin_nested = MagicMock(return_value=savepoint)
    db.execute.side_effect = [
        result(rows=[{"id": 3, "name": "Aprendiz"}]), result({"id": 41}),
        RuntimeError("fallo de carnet") if fail else result(),
    ]
    service = user_service.UserService(db)
    for method in ("_username_exists", "_email_exists", "_document_exists"):
        setattr(service, method, AsyncMock(return_value=False))
    monkeypatch.setattr(user_service, "hash_password", lambda _: "hash-de-prueba")
    monkeypatch.setattr(user_service, "_invalidate_user_caches", AsyncMock())
    wb = Workbook()
    wb.active.append(["Documento", "Correo", "Nombres"])
    wb.active.append(["900001", "test@example.com", "Prueba"])
    stream = BytesIO()
    wb.save(stream)
    output = asyncio.run(service.import_users_excel(stream.getvalue()))
    assert output["insertados"] == (0 if fail else 1)
    assert output["errores"] == (1 if fail else 0)
    savepoint.__aenter__.assert_awaited_once()
    savepoint.__aexit__.assert_awaited_once()
    if fail:
        assert savepoint.__aexit__.await_args.args[0] is RuntimeError
    else:
        assert savepoint.__aexit__.await_args.args[0] is None
    assert "INSERT INTO carnets" in str(db.execute.await_args_list[-1].args[0])


@pytest.mark.parametrize("invalidate", [
    lambda: invalidate_grupo_cache(7),
    invalidate_centro_cache,
    user_service._invalidate_user_caches,
    lambda: user_service._invalidate_user_caches(41),
])
def test_cached_carnet_refreshes_after_related_changes(monkeypatch, invalidate):
    cache = {}
    metadata = {"regional": "Risaralda", "programa_nombre": "Programa inicial", "ficha_numero": "100"}

    async def get(key):
        return cache.get(key)

    async def put(key, value, **_):
        cache[key] = value.copy()

    async def delete(*patterns):
        for key in list(cache):
            if any(fnmatch(key, pattern) for pattern in patterns):
                del cache[key]

    monkeypatch.setattr(carnet_service, "cache_get", get)
    monkeypatch.setattr(carnet_service, "cache_set", put)
    monkeypatch.setattr(carnet_service, "cache_delete", delete)
    db = AsyncMock()
    db.execute.side_effect = lambda *_: result(metadata.copy())
    service = carnet_service.CarnetService(db)

    async def scenario():
        first = await service.get_carnet_by_user(41)
        assert first["ficha_numero"] == "100"
        metadata.update(regional="Caldas", programa_nombre="Programa actualizado", ficha_numero="200")
        assert (await service.get_carnet_by_user(41))["ficha_numero"] == "100"
        await invalidate()
        fresh = await service.get_carnet_by_user(41)
        assert fresh == metadata
        assert db.execute.await_count == 2

    asyncio.run(scenario())


def test_program_update_invalidates_carnets(monkeypatch):
    db = AsyncMock()
    # La verificación de existencia utiliza Result.first(), no mappings().
    current = result()
    current.first.return_value = {"id": 8}
    updated = result({"id": 8, "name": "Nuevo programa"})
    db.execute.side_effect = [current, updated]
    invalidation = AsyncMock()
    monkeypatch.setattr("modules.programas.programa_service.invalidate_carnet_cache", invalidation)
    # modality evita la consulta de duplicado por nombre, sin dejar de escribir.
    asyncio.run(ProgramaService(db).update(8, {"modality": "Presencial"}))
    db.commit.assert_awaited_once()
    invalidation.assert_awaited_once_with()


def test_carnet_query_resolves_teacher_group_without_enrollment(monkeypatch):
    db = AsyncMock()
    db.execute.return_value = result({
        "regional": "Risaralda", "programa_nombre": "ADSO", "ficha_numero": "3171944",
        "rol_nombre": "Docente",
    })
    monkeypatch.setattr(carnet_service, "cache_get", AsyncMock(return_value=None))
    monkeypatch.setattr(carnet_service, "cache_set", AsyncMock())

    data = asyncio.run(carnet_service.CarnetService(db).get_carnet_by_user(20))
    assert data["ficha_numero"] == "3171944"
    query = str(db.execute.await_args.args[0])
    # Un docente no tiene matrícula: la ficha se resuelve por su sesión o dirección.
    assert "s.instructor_id = c.user_id" in query
    assert "f2.director_id = c.user_id" in query
    assert "m.status = 'activa'" in query
    assert "r.name IN ('Coordinador', 'Docente') AND asignacion.origen = 'direccion'" in query
    assert "r.name = 'Aprendiz' AND asignacion.origen = 'matricula'" in query
    assert "ORDER BY asignacion.prioridad" in query


def test_me_response_keeps_regional_program_and_group(monkeypatch):
    from main import app
    from core.database import get_db
    from core.security import get_current_user

    async def fake_db():
        yield None

    data = {
        "id": 1, "user_id": 41, "uuid": "test", "codigo_qr": "test",
        "estado": "Activo", "fecha_emision": "2026-11-30",
        "fecha_vencimiento": "2027-11-30", "regional": "Risaralda",
        "programa_nombre": "ADSO", "ficha_numero": "3171944",
    }
    monkeypatch.setattr(carnet_service.CarnetService, "get_carnet_by_user", AsyncMock(return_value=data))
    original = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_current_user] = lambda: {"id": 41}
    client = TestClient(app)
    try:
        response = client.get("/carnets/me")
        assert response.status_code == 200
        for field in ("regional", "programa_nombre", "ficha_numero"):
            assert response.json()[field] == data[field]
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original)
