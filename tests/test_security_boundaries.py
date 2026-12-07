"""Pruebas locales: JWT real, HTTP real en ASGI y persistencia simulada.

Ejecutar con tests/run_security.py. No inicia lifespan ni conecta a servicios.
Los xfail estrictos reproducen controles faltantes, no controles aprobados.
"""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from core.config import settings
from core.database import get_db
from core import security
from main import app
from modules.users.user_service import UserService


class FakeDB:
    def __init__(self):
        self.user = {
            "id": 101, "username": "test@example.com", "email": "test@example.com",
            "is_active": True, "role_id": 3, "role_name": "Aprendiz",
        }
        self.calls = []

    async def execute(self, query, params=None):
        self.calls.append((str(query), params))
        # Cualquier consulta no prevista falla, en lugar de tocar una BD real.
        assert "INNER JOIN roles" in str(query)
        return self

    def mappings(self):
        return self

    def first(self):
        return self.user


@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "local-test-jwt-key-" * 4)
    monkeypatch.setattr(settings, "ALGORITHM", "HS256")
    db = FakeDB()

    async def fake_db():
        yield db

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = fake_db
    client = TestClient(app)  # Sin context manager: no ejecutar lifespan.
    try:
        yield client, db
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def token(**changes):
    payload = {
        "sub": "test@example.com", "user_id": 101, "role_id": 1,
        "type": "access", "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    payload.update(changes)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def auth(value=None):
    return {"Authorization": f"Bearer {value or token()}"}


@pytest.mark.parametrize("path", [
    "/users/", "/users/202", "/users/202/foto", "/carnets/me",
    "/cache/stats", "/api/users/", "/validate/check/prueba",
])
def test_anonymous_denied_before_database(isolated, path):
    client, db = isolated
    assert client.get(path).status_code == 401
    assert db.calls == []


@pytest.mark.parametrize("kind", ["malformed", "wrong-key", "expired", "refresh", "reset", "2fa_preauth", "none"])
def test_invalid_credentials_rejected(isolated, kind):
    client, db = isolated
    if kind == "malformed":
        value = "not.a.jwt"
    elif kind == "wrong-key":
        value = jwt.encode({"sub": "test@example.com", "user_id": 101}, "wrong-key-" * 8, algorithm="HS256")
    elif kind == "expired":
        value = token(exp=datetime.now(timezone.utc) - timedelta(seconds=10))
    elif kind == "none":
        value = jwt.encode({"sub": "test@example.com", "user_id": 101, "type": "access"}, "", algorithm="none")
    else:
        value = token(type=kind)
    assert client.get("/users/", headers=auth(value)).status_code == 401
    assert db.calls == []


@pytest.mark.parametrize("role", ["Docente", "Aprendiz", "Funcionario", "Validador"])
def test_forged_admin_claim_does_not_override_database_role(isolated, role):
    client, db = isolated
    db.user["role_name"] = role
    assert client.get("/users/", headers=auth(token(role_id=1, role="Coordinador"))).status_code == 403
    assert len(db.calls) == 1


def test_removed_or_inactive_user_rejected(isolated):
    client, db = isolated
    db.user = None  # Resultado de la consulta que filtra usuarios activos.
    assert client.get("/users/", headers=auth()).status_code == 401


@pytest.mark.parametrize("method,path", [
    ("GET", "/users/202"), ("GET", "/users/202/foto"),
    ("DELETE", "/users/202/foto"), ("DELETE", "/users/202"),
])
def test_other_user_resources_denied(isolated, method, path):
    client, db = isolated
    assert client.request(method, path, headers=auth()).status_code == 403
    assert len(db.calls) == 1


@pytest.mark.parametrize("role", ["Coordinador", "Docente", "Aprendiz", "Funcionario", "Validador"])
@pytest.mark.parametrize("guard,allowed", [
    (security.get_admin_user, {"Coordinador"}),
    (security.get_validator_user, {"Validador"}),
    (security.get_docente_user, {"Docente"}),
    (security.get_aprendiz_user, {"Aprendiz"}),
])
def test_role_guard_matrix(guard, allowed, role):
    user = {"role_name": role}
    if role in allowed:
        assert asyncio.run(guard(user)) == user
    else:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(guard(user))
        assert exc.value.status_code == 403


@pytest.mark.parametrize("origin,allowed", [
    ("https://carnetisena.com", True),
    ("https://attacker.example", False),
    ("https://carnetisena.com.attacker.example", False),
])
def test_cors_preflight(isolated, origin, allowed):
    client, _ = isolated
    response = client.options("/users/", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })
    assert response.status_code == (200 if allowed else 400)
    assert response.headers.get("access-control-allow-origin") == (origin if allowed else None)


def test_no_public_upload_mount(isolated):
    client, _ = isolated
    assert client.get("/uploads/fotos/user_101.jpg").status_code == 404


@pytest.mark.parametrize("role", ["Aprendiz", "Docente", "Validador", "Funcionario"])
@pytest.mark.parametrize("target", [101, 202])
@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_only_coordinator_can_change_user_photos(
    isolated, monkeypatch, tmp_path, role, target, method
):
    client, db = isolated
    db.user["role_name"] = role
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    update_photo = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(UserService, "update_foto", update_photo)
    if method == "DELETE":
        (tmp_path / f"user_{target}.jpg").write_bytes(b"existing-photo")

    response = client.request(
        method,
        f"/users/{target}/foto",
        headers=auth(),
        files={"file": ("profile.jpg", b"new-photo", "image/jpeg")} if method == "POST" else None,
    )

    assert response.status_code == 403
    assert update_photo.await_count == 0
    assert list(tmp_path.iterdir()) == (
        [tmp_path / f"user_{target}.jpg"] if method == "DELETE" else []
    )


def test_coordinator_can_upload_and_delete_other_user_photo(isolated, monkeypatch, tmp_path):
    client, db = isolated
    db.user["role_name"] = "Coordinador"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    update_photo = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(UserService, "update_foto", update_photo)

    uploaded = client.post(
        "/users/202/foto",
        headers=auth(),
        files={"file": ("profile.jpg", b"new-photo", "image/jpeg")},
    )
    saved_photo = tmp_path / "user_202.jpg"
    assert uploaded.status_code == 200
    assert saved_photo.read_bytes() == b"new-photo"
    assert update_photo.await_count == 1
    assert update_photo.await_args.args[0] == 202
    assert update_photo.await_args.args[1].endswith("/user_202.jpg")

    deleted = client.delete("/users/202/foto", headers=auth())
    assert deleted.status_code == 200
    assert not saved_photo.exists()
    assert update_photo.await_count == 2
    assert update_photo.await_args.args == (202, None)


@pytest.mark.parametrize("target,payload", [
    (101, {"role_id": 1}), (101, {"is_active": True}),
    (202, {"nombres": "Alterado"}),
])
def test_devtools_profile_privilege_changes_denied(isolated, target, payload):
    client, db = isolated
    response = client.put(f"/users/{target}", headers=auth(), json=payload)
    assert response.status_code == 403
    assert len(db.calls) == 1


def test_own_photo_access_positive_control(isolated, monkeypatch, tmp_path):
    client, _ = isolated
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    content = b"synthetic-file-for-authorization-test"
    (tmp_path / "user_101.jpg").write_bytes(content)
    response = client.get("/users/101/foto", headers=auth())
    assert response.status_code == 200
    assert response.content == content


def test_disallowed_upload_extension(isolated, monkeypatch, tmp_path):
    client, db = isolated
    db.user["role_name"] = "Coordinador"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    response = client.post("/users/101/foto", headers=auth(), files={
        "file": ("file.html", b"test", "text/html"),
    })
    assert response.status_code == 400
    assert not list(tmp_path.iterdir())
    assert len(db.calls) == 1


def test_search_sql_parameterization():
    class SearchDB:
        async def execute(self, query, params):
            self.query, self.params = str(query), params
            return self

        def mappings(self):
            return self

        def all(self):
            return []

    db = SearchDB()
    value = "' OR 1=1 --"
    asyncio.run(UserService(db).search_users(value))
    assert value not in db.query
    assert db.params == {"term": f"%{value}%"}


@pytest.mark.xfail(strict=True, reason="SEC-01: búsqueda de usuarios sin restricción de rol/titularidad")
def test_student_cannot_search_all_users(isolated, monkeypatch):
    client, _ = isolated
    service = AsyncMock(return_value=[])
    monkeypatch.setattr(UserService, "search_users", service)
    response = client.get("/users/search?q=&estado=todos", headers=auth())
    assert response.status_code == 403
    service.assert_not_awaited()


@pytest.mark.xfail(strict=True, reason="SEC-02: extensión de imagen aceptada sin validar contenido")
def test_non_image_disguised_as_jpg_rejected(isolated, monkeypatch, tmp_path):
    client, _ = isolated
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(UserService, "update_foto", AsyncMock(return_value={"ok": True}))
    response = client.post("/users/101/foto", headers=auth(), files={
        "file": ("fake.jpg", b"this is not an image", "image/jpeg"),
    })
    assert response.status_code in (400, 415, 422)
    assert not list(tmp_path.iterdir())


@pytest.mark.xfail(strict=True, reason="SEC-03: decode_token no exige claim exp")
def test_signed_token_without_exp_rejected(isolated):
    client, db = isolated
    value = jwt.encode({"sub": "test@example.com", "user_id": 101, "type": "access"}, settings.SECRET_KEY, algorithm="HS256")
    assert client.get("/users/", headers=auth(value)).status_code == 401
    assert db.calls == []
