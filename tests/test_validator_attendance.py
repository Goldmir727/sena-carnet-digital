import asyncio
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock

from modules.validation.validation_service import ValidationService


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def all(self):
        return self._rows


class _HistoryDB:
    def __init__(self, attendance_rows):
        self.attendance_rows = attendance_rows
        self.calls = []
        self.rollback = AsyncMock()

    async def execute(self, query, params):
        sql = str(query)
        self.calls.append((sql, params))
        if "FROM asistencias a" in sql:
            return _Rows(self.attendance_rows)
        if "FROM access_logs l" in sql:
            return _Rows([])
        raise AssertionError(f"Consulta no esperada: {sql}")


def test_validator_ingress_is_inserted_in_shared_attendance_table(monkeypatch):
    import modules.validation.validation_service as validation_module

    monkeypatch.setattr(validation_module, "cache_delete", AsyncMock())
    db = AsyncMock()
    service = ValidationService(db)

    asyncio.run(service._register_center_entry(42, "Entrada principal"))

    query, params = db.execute.await_args.args
    assert "INSERT INTO asistencias" in str(query)
    assert "session_id, event_id, user_id, status, time, observations" in str(query)
    assert params["user_id"] == 42
    assert params["observations"] == (
        "Acceso al centro de formación - Entrada principal"
    )
    db.commit.assert_awaited_once()
    db.rollback.assert_not_awaited()


def test_access_history_combines_class_event_and_center_attendance_by_date():
    now = datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc)
    db = _HistoryDB([
        {
            "id": 3,
            "user_id": 42,
            "timestamp": now,
            "movement": "Entrada",
            "center": "Acceso al centro de formación",
        },
        {
            "id": 2,
            "user_id": 42,
            "timestamp": now - timedelta(hours=1),
            "movement": "Asistencia",
            "center": "Feria SENA",
        },
        {
            "id": 1,
            "user_id": 42,
            "timestamp": now - timedelta(hours=2),
            "movement": "Asistencia",
            "center": "Ficha 123",
        },
    ])
    service = ValidationService(db)

    records = asyncio.run(
        service.access_history(
            42,
            desde=date(2026, 11, 30),
            hasta=date(2026, 11, 30),
        )
    )

    assert [record["id"] for record in records] == [3, 2, 1]
    assert [record["movement"] for record in records] == [
        "Entrada",
        "Asistencia",
        "Asistencia",
    ]
    assert db.calls[0][1]["desde"] == date(2026, 11, 30)
    assert db.calls[0][1]["hasta"] == date(2026, 12, 1)
    assert db.calls[1][1]["desde"] == date(2026, 11, 30)


def test_access_history_casts_optional_dates_for_asyncpg():
    # asyncpg no puede inferir el tipo de un parámetro NULL en "IS NULL";
    # sin el CAST, el historial sin filtros falla con AmbiguousParameterError.
    db = _HistoryDB([])
    service = ValidationService(db)

    asyncio.run(service.access_history(42))

    assert db.calls
    for sql, _ in db.calls:
        assert ":desde IS NULL" not in sql
        assert ":hasta IS NULL" not in sql
        assert "CAST(:desde AS timestamptz)" in sql
        assert "CAST(:hasta AS timestamptz)" in sql
