"""Regresión del guardado de docentes con sesión DB simulada."""
import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from modules.grupos.grupo_service import GrupoService


class Result:
    def __init__(self, value):
        self.value = value

    def mappings(self):
        return self

    def first(self):
        return self.value


@pytest.mark.parametrize("existing,added,skipped", [(None, 1, 0), ({"id": 99}, 0, 1)])
def test_assignment_commits_and_reports_actual_changes(monkeypatch, existing, added, skipped):
    db = AsyncMock()
    db.execute.side_effect = [
        Result({"director_id": 1}), Result(existing),
        *([Result(None)] if added else []),
    ]
    service = GrupoService(db)
    service._grupo_exists = AsyncMock(return_value=True)
    service._usuarios_exist = AsyncMock(return_value=True)
    service._usuarios_tienen_rol = AsyncMock(return_value=True)
    invalidate = AsyncMock()
    monkeypatch.setattr("modules.grupos.grupo_service.invalidate_grupo_cache", invalidate)

    result = asyncio.run(service.add_docentes(7, [20, 20]))
    assert result["agregados"] == added
    assert result["omitidos_duplicados"] == skipped
    db.commit.assert_awaited_once()
    invalidate.assert_awaited_once_with(7)
    service._usuarios_tienen_rol.assert_awaited_once_with([20, 20], "Docente")
    if added:
        query, params = db.execute.await_args_list[-1].args
        assert "INSERT INTO sesiones" in str(query)
        assert params == {"g": 7, "u": 20}


def test_assignment_rejects_non_teachers_before_writing():
    db = AsyncMock()
    service = GrupoService(db)
    service._grupo_exists = AsyncMock(return_value=True)
    service._usuarios_exist = AsyncMock(return_value=True)
    service._usuarios_tienen_rol = AsyncMock(return_value=False)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(service.add_docentes(7, [20]))
    assert exc.value.status_code == 400
    db.execute.assert_not_awaited()
    db.commit.assert_not_awaited()
