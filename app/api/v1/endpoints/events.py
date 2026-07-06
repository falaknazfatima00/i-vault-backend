from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime, timezone, timedelta

from app.db.session import get_db
from app.api.deps import authenticate_device
from app.models.device import Device, UserDevice, DeviceCommand
from app.models.event import SecurityEvent
from app.schemas.device import EventRequest, PairingEventRequest, CommandResponse, CommandConfirmRequest, HeartbeatRequest, SetupStepRequest, EnrollmentRequest

router = APIRouter()

# Simple in-memory rate limiter for pairing events
_pairing_rate_limit: dict = {}


def _check_rate_limit(ip: str, max_requests: int = 5, window_seconds: int = 60) -> bool:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=window_seconds)
    if ip not in _pairing_rate_limit:
        _pairing_rate_limit[ip] = []
    _pairing_rate_limit[ip] = [t for t in _pairing_rate_limit[ip] if t > cutoff]
    if len(_pairing_rate_limit[ip]) >= max_requests:
        return False
    _pairing_rate_limit[ip].append(now)
    return True


@router.post("/events", status_code=201)
async def receive_event(
    *,
    db: AsyncSession = Depends(get_db),
    event_in: EventRequest,
    device: Device = Depends(authenticate_device),
) -> Any:
    event = SecurityEvent(
        device_id=event_in.device_id,
        event_type=event_in.event_type,
        method=event_in.method,
        user_identifier=event_in.user_identifier,
        details=event_in.details,
    )
    db.add(event)
    await db.commit()
    return {"status": "recorded", "id": event.id}


@router.post("/events/pairing", status_code=200)
async def receive_pairing_event(
    *,
    request: Request,
    db: AsyncSession = Depends(get_db),
    event_in: PairingEventRequest,
) -> Any:
    client_ip = request.client.host if request.client else "unknown"
    if not _check_rate_limit(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many pairing requests. Try again later."
        )

    from app.api.v1.endpoints.devices import _pending_pairings
    pending = _pending_pairings.get(event_in.device_id)
    if not pending:
        raise HTTPException(status_code=404, detail="No pending pairing for this device")

    if datetime.now(timezone.utc) - pending["created_at"] > timedelta(minutes=5):
        del _pending_pairings[event_in.device_id]
        raise HTTPException(status_code=410, detail="Pairing request expired")

    result = await db.execute(
        select(UserDevice).where(
            UserDevice.device_id == event_in.device_id,
            UserDevice.is_primary_owner == True,
        )
    )
    if result.scalars().first():
        raise HTTPException(status_code=409, detail="Device already has an owner")

    user_device = UserDevice(
        user_id=pending["user_id"],
        device_id=event_in.device_id,
        is_primary_owner=True,
    )
    db.add(user_device)

    event = SecurityEvent(
        device_id=event_in.device_id,
        event_type="pairing_button_press",
        details={"paired_user_id": str(pending["user_id"])},
    )
    db.add(event)

    del _pending_pairings[event_in.device_id]
    await db.commit()

    return {"status": "paired", "device_id": event_in.device_id}


@router.post("/devices/{device_id}/heartbeat")
async def device_heartbeat(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    heartbeat_in: HeartbeatRequest,
    device: Device = Depends(authenticate_device),
) -> Any:
    if heartbeat_in.firmware_version:
        device.firmware_version = heartbeat_in.firmware_version
    if heartbeat_in.wifi_ssid is not None:
        device.wifi_ssid = heartbeat_in.wifi_ssid
    if heartbeat_in.wifi_rssi is not None:
        device.wifi_rssi = heartbeat_in.wifi_rssi
    if heartbeat_in.wifi_ip is not None:
        device.wifi_ip = heartbeat_in.wifi_ip
    device.last_online = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "ok"}


@router.get("/devices/{device_id}/commands", response_model=List[CommandResponse])
async def get_pending_commands(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    device: Device = Depends(authenticate_device),
) -> Any:
    result = await db.execute(
        select(DeviceCommand).where(
            DeviceCommand.device_id == device_id,
            DeviceCommand.status == "pending",
        ).order_by(DeviceCommand.created_at.asc())
    )
    return result.scalars().all()


@router.post("/devices/{device_id}/commands/{cmd_id}/confirm")
async def confirm_command(
    *,
    device_id: str,
    cmd_id: int,
    db: AsyncSession = Depends(get_db),
    confirm_in: CommandConfirmRequest,
    device: Device = Depends(authenticate_device),
) -> Any:
    result = await db.execute(
        select(DeviceCommand).where(
            DeviceCommand.id == cmd_id,
            DeviceCommand.device_id == device_id,
        )
    )
    command = result.scalars().first()
    if not command:
        raise HTTPException(status_code=404, detail="Command not found")

    command.status = confirm_in.status
    command.executed_at = datetime.now(timezone.utc)
    await db.commit()

    return {"status": "confirmed", "command_id": cmd_id}


@router.post("/events/setup-step", status_code=200)
async def receive_setup_step(
    *,
    db: AsyncSession = Depends(get_db),
    step_in: SetupStepRequest,
    device: Device = Depends(authenticate_device),
) -> Any:
    if step_in.step not in ("pin_changed", "fp_enrolled"):
        raise HTTPException(status_code=400, detail="Invalid step. Must be 'pin_changed' or 'fp_enrolled'")

    event = SecurityEvent(
        device_id=step_in.device_id,
        event_type="setup_step",
        details={"step": step_in.step},
    )
    db.add(event)

    if step_in.step == "fp_enrolled":
        device.setup_complete = True
        completion_event = SecurityEvent(
            device_id=step_in.device_id,
            event_type="setup_complete",
            details={"message": "Device setup completed"},
        )
        db.add(completion_event)

    await db.commit()
    return {"status": "recorded", "step": step_in.step, "setup_complete": device.setup_complete}


@router.post("/events/enrollment", status_code=200)
async def receive_enrollment_event(
    *,
    db: AsyncSession = Depends(get_db),
    enrollment_in: EnrollmentRequest,
    device: Device = Depends(authenticate_device),
) -> Any:
    from app.models.device import DeviceUser

    result = await db.execute(
        select(DeviceUser).where(
            DeviceUser.device_id == enrollment_in.device_id,
            DeviceUser.user_identifier == enrollment_in.user_identifier,
        )
    )
    device_user = result.scalars().first()

    if device_user:
        device_user.has_fingerprint = True
        device_user.fingerprint_template_id = enrollment_in.finger_slot

    event = SecurityEvent(
        device_id=enrollment_in.device_id,
        event_type="enrollment_complete",
        user_identifier=enrollment_in.user_identifier,
        details={"finger_slot": enrollment_in.finger_slot},
    )
    db.add(event)
    await db.commit()

    return {"status": "enrolled", "user_identifier": enrollment_in.user_identifier, "finger_slot": enrollment_in.finger_slot}
