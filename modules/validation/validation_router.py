from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import get_db
from core.security import get_current_user, get_validator_user
from modules.validation.validation_schema import (
    AccessHistoryResponse,
    ValidateQRRequest,
    ValidationResponse,
)
from modules.validation.validation_service import ValidationService

router = APIRouter(prefix="/validate", tags=["Validación QR"])


@router.get("/access-history/me", response_model=list[AccessHistoryResponse])
async def access_history(
    limit: int = 30,
    desde: date | None = Query(None, description="Fecha inicial, inclusive (YYYY-MM-DD)."),
    hasta: date | None = Query(None, description="Fecha final, inclusive (YYYY-MM-DD)."),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if desde is not None and hasta is not None and desde > hasta:
        raise HTTPException(status_code=400, detail="La fecha inicial no puede ser posterior a la fecha final.")
    service = ValidationService(db)
    return await service.access_history(
        current_user["id"],
        min(max(limit, 1), 100),
        desde=desde,
        hasta=hasta,
    )


@router.post("/qr", response_model=ValidationResponse, status_code=status.HTTP_200_OK)
async def validate_qr(
    body: ValidateQRRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_validator_user)
):
    ubicacion = request.headers.get("X-Ubicacion")
    service = ValidationService(db)
    return await service.validate_qr(
        body.qr_token,
        ubicacion,
        current_user["role_name"],
    )


@router.get("/check/{codigo}", response_model=ValidationResponse, status_code=status.HTTP_200_OK)
async def check_carnet_status(
    codigo: str = Path(..., description="ID numérico del carnet o su UUID (código único)."),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_validator_user)
):
    from sqlalchemy import text
    if codigo.isdigit():
        res = await db.execute(
            text(
                "SELECT CASE WHEN c.expiration_date < CURRENT_DATE THEN 'Vencido' ELSE 'Activo' END AS estado, "
                "u.id AS user_id, u.name AS nombres, u.last_name AS apellidos "
                "FROM carnets c JOIN users u ON u.id=c.user_id WHERE c.id = :id;"
            ),
            {"id": int(codigo)},
        )
    else:
        res = await db.execute(
            text(
                "SELECT CASE WHEN c.expiration_date < CURRENT_DATE THEN 'Vencido' ELSE 'Activo' END AS estado, "
                "u.id AS user_id, u.name AS nombres, u.last_name AS apellidos "
                "FROM carnets c JOIN users u ON u.id=c.user_id WHERE c.qr_code = :codigo;"
            ),
            {"codigo": codigo},
        )
    row = res.mappings().first()
    if not row:
        return {"permitido": False, "mensaje": "Carnet no encontrado", "usuario": None, "carnet_estado": None}
    permitido = row["estado"] == "Activo"
    return {
        "permitido": permitido,
        "mensaje": "Acceso Permitido" if permitido else f"Acceso Denegado - Carnet {row['estado']}",
        "usuario": {"id": row["user_id"], "nombres": row["nombres"], "apellidos": row["apellidos"]},
        "carnet_estado": row["estado"],
    }
