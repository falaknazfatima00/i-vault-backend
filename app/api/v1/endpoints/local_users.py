from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.session import get_db
from app.api.deps import get_current_user, _check_ownership
from app.models.user import User
from app.models.device import DeviceUser, UserDevice
from app.schemas.device import LocalUserCreateRequest, LocalUserResponse, LocalUserUpdatePermissions

router = APIRouter()


@router.get("/devices/{device_id}/local-users", response_model=List[LocalUserResponse])
async def list_local_users(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    if not user_device or not user_device.is_primary_owner:
        if user.role not in ("super_admin", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the device owner can list local users"
            )

    result = await db.execute(
        select(DeviceUser).where(DeviceUser.device_id == device_id)
    )
    users = result.scalars().all()
    return users


@router.post("/devices/{device_id}/local-users", response_model=LocalUserResponse, status_code=201)
async def add_local_user(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    user_in: LocalUserCreateRequest,
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    if not user_device or not user_device.is_primary_owner:
        if user.role not in ("super_admin", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the device owner can add local users"
            )

    # Validate that the email is registered in the users table
    from app.models.user import User as UserModel
    result = await db.execute(select(UserModel).where(UserModel.email == user_in.user_identifier))
    registered_user = result.scalars().first()
    if not registered_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is not registered on the app"
        )

    # Check duplicate in device_users
    result = await db.execute(
        select(DeviceUser).where(
            DeviceUser.device_id == device_id,
            DeviceUser.user_identifier == user_in.user_identifier,
        )
    )
    if result.scalars().first():
        raise HTTPException(status_code=409, detail="User already added to this device")

    permissions = user_in.permissions or {
        "can_lock_unlock": True,
        "can_view_history": True,
        "can_view_alerts": True,
        "can_manage_settings": False,
    }

    # 1. Create device_users record (for local PIN/fingerprint access + permissions)
    local_user = DeviceUser(
        device_id=device_id,
        user_identifier=user_in.user_identifier,
        display_name=user_in.display_name,
        access_level=user_in.access_level,
        permissions=permissions,
    )
    db.add(local_user)

    # 2. Create user_devices record (for backend API access)
    # This allows the user to call GET /devices, GET /devices/{id}/status, etc.
    existing_pairing = await db.execute(
        select(UserDevice).where(
            UserDevice.user_id == registered_user.id,
            UserDevice.device_id == device_id,
        )
    )
    if not existing_pairing.scalars().first():
        user_device_record = UserDevice(
            user_id=registered_user.id,
            device_id=device_id,
            is_primary_owner=False,
        )
        db.add(user_device_record)

    await db.commit()
    await db.refresh(local_user)

    return local_user


@router.put("/devices/{device_id}/local-users/{local_user_id}/permissions", response_model=LocalUserResponse)
async def update_local_user_permissions(
    *,
    device_id: str,
    local_user_id: int,
    db: AsyncSession = Depends(get_db),
    permissions_in: LocalUserUpdatePermissions,
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    if not user_device or not user_device.is_primary_owner:
        if user.role not in ("super_admin", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the device owner can update permissions"
            )

    result = await db.execute(
        select(DeviceUser).where(
            DeviceUser.id == local_user_id,
            DeviceUser.device_id == device_id,
        )
    )
    local_user = result.scalars().first()
    if not local_user:
        raise HTTPException(status_code=404, detail="Local user not found")

    local_user.permissions = permissions_in.permissions
    await db.commit()
    await db.refresh(local_user)

    return local_user


@router.delete("/devices/{device_id}/local-users/{local_user_id}")
async def remove_local_user(
    *,
    device_id: str,
    local_user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    if not user_device or not user_device.is_primary_owner:
        if user.role not in ("super_admin", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the device owner can remove local users"
            )

    result = await db.execute(
        select(DeviceUser).where(
            DeviceUser.id == local_user_id,
            DeviceUser.device_id == device_id,
        )
    )
    local_user = result.scalars().first()
    if not local_user:
        raise HTTPException(status_code=404, detail="Local user not found")

    # 1. Delete device_users record (local PIN/fingerprint access)
    await db.delete(local_user)

    # 2. Delete user_devices record (backend API access)
    # Look up the user by email to find their UUID
    from app.models.user import User as UserModel
    result = await db.execute(
        select(UserModel).where(UserModel.email == local_user.user_identifier)
    )
    registered_user = result.scalars().first()
    if registered_user:
        result = await db.execute(
            select(UserDevice).where(
                UserDevice.user_id == registered_user.id,
                UserDevice.device_id == device_id,
            )
        )
        user_device_record = result.scalars().first()
        if user_device_record:
            await db.delete(user_device_record)

    await db.commit()

    return {"status": "removed", "id": local_user_id}
