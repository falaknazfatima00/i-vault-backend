from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func as sql_func
from datetime import datetime, timezone

from app.db.session import get_db
from app.api.deps import get_current_user, require_role, _check_ownership, generate_api_key, check_permission, authenticate_device
from app.models.user import User
from app.models.device import Device, UserDevice, DeviceSettings, DeviceCommand, DeviceUser
from app.models.telemetry import TelemetryLog
from app.models.event import SecurityEvent
from app.models.audit import AuditLog
from app.schemas.device import (
    DeviceRegisterRequest, DeviceRegisterResponse,
    DevicePairRequest, DevicePairResponse,
    DeviceProvisionRequest, DeviceProvisionResponse,
    DeviceResponse, DeviceStatusResponse,
    HistoryResponse, EventLogResponse, DeviceStatsResponse,
    CommandResponse, UnlockRequest,
    DeviceSettingsResponse, DeviceSettingsUpdate,
    EnrollFingerprintCommand,
)

router = APIRouter()

# In-memory pending pairings (replace with Redis/DB in production)
_pending_pairings: dict = {}


# ============================================================
# Admin: Register Device
# ============================================================

@router.post("/device/register", response_model=DeviceRegisterResponse)
async def register_device(
    *,
    db: AsyncSession = Depends(get_db),
    device_in: DeviceRegisterRequest,
    current_user: User = Depends(require_role("super_admin", "admin")),
) -> Any:
    result = await db.execute(select(Device).where(Device.device_id == device_in.device_id))
    if result.scalars().first():
        raise HTTPException(status_code=409, detail="Device already registered")

    api_key = generate_api_key()
    device = Device(
        device_id=device_in.device_id,
        device_name=device_in.device_name,
        qr_code=device_in.qr_code,
        api_key=api_key,
        firmware_version=device_in.firmware_version,
        status="active",
    )
    db.add(device)

    settings = DeviceSettings(device_id=device_in.device_id)
    db.add(settings)

    audit = AuditLog(
        user_id=current_user.id,
        action="device_register",
        target_type="device",
        target_id=device_in.device_id,
        details={"device_name": device_in.device_name},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(device)

    return DeviceRegisterResponse(
        device_id=device.device_id,
        device_name=device.device_name,
        api_key=api_key,
        status=device.status,
        created_at=device.created_at,
    )


# ============================================================
# ESP32: Self-Provision (no auth required)
# ============================================================

@router.post("/devices/provision", response_model=DeviceProvisionResponse)
async def provision_device(
    *,
    db: AsyncSession = Depends(get_db),
    provision_in: DeviceProvisionRequest,
) -> Any:
    result = await db.execute(select(Device).where(Device.device_id == provision_in.device_id))
    device = result.scalars().first()

    if device:
        if device.api_key:
            return DeviceProvisionResponse(
                device_id=device.device_id,
                api_key=device.api_key,
                status=device.status,
            )
        api_key = generate_api_key()
        device.api_key = api_key
        if provision_in.firmware_version:
            device.firmware_version = provision_in.firmware_version
        device.last_online = datetime.now(timezone.utc)
        await db.commit()
        return DeviceProvisionResponse(
            device_id=device.device_id,
            api_key=api_key,
            status=device.status,
        )

    api_key = generate_api_key()
    device = Device(
        device_id=provision_in.device_id,
        device_name="i-Vault Safe",
        api_key=api_key,
        firmware_version=provision_in.firmware_version,
        status="active",
    )
    db.add(device)

    settings = DeviceSettings(device_id=provision_in.device_id)
    db.add(settings)

    await db.commit()
    await db.refresh(device)

    return DeviceProvisionResponse(
        device_id=device.device_id,
        api_key=api_key,
        status=device.status,
    )


# ============================================================
# User: Pair to Device
# ============================================================

@router.post("/devices/pair", response_model=DevicePairResponse)
async def pair_device(
    *,
    db: AsyncSession = Depends(get_db),
    pair_in: DevicePairRequest,
    current_user: User = Depends(get_current_user),
) -> Any:
    result = await db.execute(select(Device).where(Device.device_id == pair_in.device_id))
    device = result.scalars().first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    result = await db.execute(
        select(UserDevice).where(
            UserDevice.device_id == pair_in.device_id,
            UserDevice.is_primary_owner == True,
        )
    )
    if result.scalars().first():
        raise HTTPException(status_code=409, detail="Device already has an owner")

    result = await db.execute(
        select(UserDevice).where(
            UserDevice.user_id == current_user.id,
            UserDevice.device_id == pair_in.device_id,
        )
    )
    if result.scalars().first():
        raise HTTPException(status_code=409, detail="Already paired to this device")

    _pending_pairings[pair_in.device_id] = {
        "user_id": current_user.id,
        "device_id": pair_in.device_id,
        "api_key": device.api_key,
        "created_at": datetime.now(timezone.utc),
    }

    return DevicePairResponse(
        status="pending",
        device_id=pair_in.device_id,
        api_key=device.api_key,
        is_primary_owner=False,
        paired_at=None,
    )


# ============================================================
# User: List My Devices
# ============================================================

@router.get("/devices", response_model=List[DeviceResponse])
async def list_my_devices(
    *,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    if current_user.role in ("super_admin", "admin"):
        result = await db.execute(select(Device))
        devices = result.scalars().all()
        return [
            DeviceResponse(
                device_id=d.device_id,
                device_name=d.device_name,
                firmware_version=d.firmware_version,
                last_online=d.last_online,
                status=d.status,
            )
            for d in devices
        ]

    result = await db.execute(
        select(Device, UserDevice).join(
            UserDevice, Device.device_id == UserDevice.device_id
        ).where(UserDevice.user_id == current_user.id)
    )
    rows = result.all()
    return [
        DeviceResponse(
            device_id=device.device_id,
            device_name=device.device_name,
            firmware_version=device.firmware_version,
            last_online=device.last_online,
            status=device.status,
            is_primary_owner=ud.is_primary_owner,
            paired_at=ud.paired_at,
        )
        for device, ud in rows
    ]


# ============================================================
# User: Get Device Details
# ============================================================

@router.get("/devices/{device_id}", response_model=DeviceResponse)
async def get_device(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    result = await db.execute(select(Device).where(Device.device_id == device_id))
    device = result.scalars().first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    is_owner = False
    paired_at = None
    if user_device:
        is_owner = user_device.is_primary_owner
        paired_at = user_device.paired_at
    elif user.role in ("super_admin", "admin"):
        is_owner = True

    return DeviceResponse(
        device_id=device.device_id,
        device_name=device.device_name,
        firmware_version=device.firmware_version,
        last_online=device.last_online,
        status=device.status,
        is_primary_owner=is_owner,
        paired_at=paired_at,
    )


# ============================================================
# User: Get Device Status (latest telemetry)
# ============================================================

@router.get("/devices/{device_id}/status", response_model=DeviceStatusResponse)
async def get_device_status(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    await _check_ownership(device_id, db, current_user)

    result = await db.execute(select(Device).where(Device.device_id == device_id))
    device = result.scalars().first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    result = await db.execute(
        select(TelemetryLog)
        .where(TelemetryLog.device_id == device_id)
        .order_by(TelemetryLog.created_at.desc())
        .limit(1)
    )
    telemetry = result.scalars().first()

    settings_result = await db.execute(
        select(DeviceSettings).where(DeviceSettings.device_id == device_id)
    )
    device_settings = settings_result.scalars().first()

    return DeviceStatusResponse(
        device_id=device.device_id,
        device_name=device.device_name,
        firmware_version=device.firmware_version,
        last_online=device.last_online,
        lock_state=telemetry.lock_state if telemetry else None,
        temp=float(telemetry.temp) if telemetry and telemetry.temp else None,
        humidity=float(telemetry.humidity) if telemetry and telemetry.humidity else None,
        battery_level=telemetry.battery_level if telemetry else None,
        door_status=telemetry.door_status if telemetry else None,
        status=device.status,
        wifi_ssid=device.wifi_ssid,
        wifi_rssi=device.wifi_rssi,
        wifi_ip=device.wifi_ip,
        temp_unit=device_settings.temp_unit if device_settings else 'C',
        setup_complete=device.setup_complete if device.setup_complete else False,
    )


# ============================================================
# User: Get Device History
# ============================================================

@router.get("/devices/{device_id}/history", response_model=HistoryResponse)
async def get_device_history(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(check_permission("can_view_history")),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Any:
    await _check_ownership(device_id, db, current_user)

    count_result = await db.execute(
        select(sql_func.count()).select_from(SecurityEvent).where(SecurityEvent.device_id == device_id)
    )
    total = count_result.scalar() or 0

    result = await db.execute(
        select(SecurityEvent)
        .where(SecurityEvent.device_id == device_id)
        .order_by(SecurityEvent.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    events = result.scalars().all()

    enriched_events = []
    for e in events:
        user_display_name = None
        user_access_level = None
        if e.user_identifier:
            du_result = await db.execute(
                select(DeviceUser).where(
                    DeviceUser.device_id == device_id,
                    DeviceUser.user_identifier == e.user_identifier,
                )
            )
            du = du_result.scalars().first()
            if du:
                user_display_name = du.display_name
                user_access_level = du.access_level

        enriched_events.append(EventLogResponse(
            id=e.id,
            event_type=e.event_type,
            method=e.method,
            user_identifier=e.user_identifier,
            user_display_name=user_display_name,
            user_access_level=user_access_level,
            details=e.details,
            created_at=e.created_at,
        ))

    return HistoryResponse(
        device_id=device_id,
        events=enriched_events,
        total=total,
        limit=limit,
        offset=offset,
    )


# ============================================================
# User: Get Device Alerts (tamper + door events)
# ============================================================

@router.get("/devices/{device_id}/alerts", response_model=List[EventLogResponse])
async def get_device_alerts(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(check_permission("can_view_alerts")),
) -> Any:
    await _check_ownership(device_id, db, current_user)

    result = await db.execute(
        select(SecurityEvent)
        .where(
            SecurityEvent.device_id == device_id,
            SecurityEvent.event_type.in_(["tamper", "door_open", "lock_fail", "tamper_alert", "door_opened", "failed_access"]),
        )
        .order_by(SecurityEvent.created_at.desc())
        .limit(50)
    )
    events = result.scalars().all()

    enriched_events = []
    for e in events:
        user_display_name = None
        user_access_level = None
        if e.user_identifier:
            du_result = await db.execute(
                select(DeviceUser).where(
                    DeviceUser.device_id == device_id,
                    DeviceUser.user_identifier == e.user_identifier,
                )
            )
            du = du_result.scalars().first()
            if du:
                user_display_name = du.display_name
                user_access_level = du.access_level

        enriched_events.append(EventLogResponse(
            id=e.id,
            event_type=e.event_type,
            method=e.method,
            user_identifier=e.user_identifier,
            user_display_name=user_display_name,
            user_access_level=user_access_level,
            details=e.details,
            created_at=e.created_at,
        ))

    return enriched_events


# ============================================================
# User: Get Device Stats
# ============================================================

@router.get("/devices/{device_id}/stats", response_model=DeviceStatsResponse)
async def get_device_stats(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    await _check_ownership(device_id, db, current_user)

    result = await db.execute(
        select(sql_func.count()).select_from(SecurityEvent).where(
            SecurityEvent.device_id == device_id,
            SecurityEvent.event_type == "unlock",
        )
    )
    total_unlocks = result.scalar() or 0

    result = await db.execute(
        select(sql_func.count()).select_from(SecurityEvent).where(
            SecurityEvent.device_id == device_id,
        )
    )
    total_events = result.scalar() or 0

    result = await db.execute(
        select(sql_func.count()).select_from(SecurityEvent).where(
            SecurityEvent.device_id == device_id,
            SecurityEvent.event_type == "tamper",
        )
    )
    total_tamper = result.scalar() or 0

    result = await db.execute(
        select(sql_func.extract("day", sql_func.now() - Device.created_at)).where(
            Device.device_id == device_id,
        )
    )
    days_active = int(result.scalar() or 0)

    return DeviceStatsResponse(
        device_id=device_id,
        total_unlocks=total_unlocks,
        total_events=total_events,
        total_tamper_events=total_tamper,
        days_active=days_active,
    )


# ============================================================
# User: Lock/Unlock Device
# ============================================================

@router.post("/devices/{device_id}/unlock", response_model=CommandResponse)
async def unlock_device(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(check_permission("can_lock_unlock")),
    body: UnlockRequest,
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    command = DeviceCommand(
        device_id=device_id,
        command="unlock",
        pin_hash=body.pin_hash,
        status="pending",
        issued_by=user.id,
    )
    db.add(command)
    await db.commit()
    await db.refresh(command)

    return command


@router.post("/devices/{device_id}/lock", response_model=CommandResponse)
async def lock_device(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(check_permission("can_lock_unlock")),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    command = DeviceCommand(
        device_id=device_id,
        command="lock",
        status="pending",
        issued_by=user.id,
    )
    db.add(command)
    await db.commit()
    await db.refresh(command)

    return command


# ============================================================
# User: Enroll Fingerprint for Another User
# ============================================================

@router.post("/devices/{device_id}/enroll-fingerprint", response_model=CommandResponse)
async def enroll_fingerprint_command(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    body: EnrollFingerprintCommand,
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    if not user_device or not user_device.is_primary_owner:
        raise HTTPException(status_code=403, detail="Only the owner can enroll fingerprints")

    result = await db.execute(
        select(DeviceUser).where(
            DeviceUser.device_id == device_id,
            DeviceUser.user_identifier == body.user_identifier,
        )
    )
    device_user = result.scalars().first()
    if not device_user:
        raise HTTPException(status_code=404, detail="User not found on this device")

    command = DeviceCommand(
        device_id=device_id,
        command="enroll_fingerprint",
        params={"user_identifier": body.user_identifier},
        status="pending",
        issued_by=user.id,
    )
    db.add(command)
    await db.commit()
    await db.refresh(command)

    return command


# ============================================================
# User: Get Device Settings
# ============================================================

@router.get("/devices/{device_id}/settings", response_model=DeviceSettingsResponse)
async def get_device_settings(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    await _check_ownership(device_id, db, current_user)

    result = await db.execute(select(DeviceSettings).where(DeviceSettings.device_id == device_id))
    settings = result.scalars().first()
    if not settings:
        raise HTTPException(status_code=404, detail="Device settings not found")

    return settings


# ============================================================
# ESP32: Get Device Settings (device API key auth)
# ============================================================

@router.get("/devices/{device_id}/settings/device", response_model=DeviceSettingsResponse)
async def get_device_settings_for_device(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    device: Device = Depends(authenticate_device),
) -> Any:
    result = await db.execute(select(DeviceSettings).where(DeviceSettings.device_id == device_id))
    settings = result.scalars().first()
    if not settings:
        raise HTTPException(status_code=404, detail="Device settings not found")

    return settings


# ============================================================
# User: Update Device Settings (Owner Only)
# ============================================================

@router.put("/devices/{device_id}/settings", response_model=DeviceSettingsResponse)
async def update_device_settings(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    settings_in: DeviceSettingsUpdate,
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    if not user_device or not user_device.is_primary_owner:
        raise HTTPException(status_code=403, detail="Only the owner can modify device settings")

    result = await db.execute(select(DeviceSettings).where(DeviceSettings.device_id == device_id))
    settings = result.scalars().first()
    if not settings:
        raise HTTPException(status_code=404, detail="Device settings not found")

    update_data = settings_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(settings, field, value)

    await db.commit()
    await db.refresh(settings)

    return settings
