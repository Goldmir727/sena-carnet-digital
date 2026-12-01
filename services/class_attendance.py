"""La fecha límite del primer QR no cambia al recuperar la sesión."""
import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

from core.config import settings
from fastapi import HTTPException

# El primer QR de una clase siempre dura 15 minutos. El QR de tardanzas
# queda disponible hasta que el docente cierre la sesión.
CLASS_QR_MINUTES = 15


def late_token(original: str) -> str:
    message = json.dumps({"type": "clase", "phase": "tarde", "original": original}).encode()
    signature = hmac.new(settings.QR_SECRET.encode(), message, hashlib.sha256).hexdigest()
    return f"{base64.urlsafe_b64encode(message).decode()}.{signature}"


def attendance_status(deadline, late: bool, now=None) -> str:
    if deadline is None:
        raise HTTPException(400, "La sesión no tiene un plazo de asistencia válido.")
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    if late and now < deadline:
        raise HTTPException(400, "El registro de llegadas tarde aún no está habilitado.")
    if not late and now >= deadline:
        raise HTTPException(400, "El QR inicial expiró. Escanea el QR de llegada tarde.")
    return "tarde" if late else "presente"
