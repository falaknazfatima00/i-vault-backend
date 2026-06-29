from typing import Any
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.api.deps import authenticate_device
from app.models.device import Device
from app.models.telemetry import TelemetryLog
from app.schemas.device import TelemetryRequest

router = APIRouter()


@router.post("/telemetry", status_code=201)
async def receive_telemetry(
    *,
    db: AsyncSession = Depends(get_db),
    telemetry_in: TelemetryRequest,
    device: Device = Depends(authenticate_device),
) -> Any:
    log = TelemetryLog(
        device_id=telemetry_in.device_id,
        temp=telemetry_in.temp,
        humidity=telemetry_in.humidity,
        battery_level=telemetry_in.battery_level,
        door_status=telemetry_in.door_status,
        lock_state=telemetry_in.lock_state,
    )
    db.add(log)
    await db.commit()

    return {"status": "recorded", "id": log.id}
