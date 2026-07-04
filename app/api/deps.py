from typing import Generator, Annotated, List, Callable
from functools import wraps
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer, APIKeyHeader
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import secrets

from app.core.config import settings
from app.core import security
from app.db.session import get_db
from app.models.user import User
from app.models.device import Device, UserDevice
from app.schemas.user import TokenPayload

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)

X_DEVICE_KEY_HEADER = APIKeyHeader(name="X-Device-Key", auto_error=False)


# ============================================================
# Core Auth Dependency
# ============================================================

async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    token: Annotated[str, Depends(reusable_oauth2)]
) -> User:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (JWTError, Exception):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )

    result = await db.execute(select(User).where(User.id == token_data.sub))
    user = result.scalars().first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")
    return user


# ============================================================
# RBAC Dependencies
# ============================================================

def require_role(*allowed_roles: str):
    """Check that the current user has one of the allowed roles."""
    async def role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not authorized. Required: {', '.join(allowed_roles)}"
            )
        return current_user
    return role_checker


async def require_ownership(
    device_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: User = Depends(get_current_user),
) -> tuple:
    """Check that the current user owns (or has access to) the device.
    Returns (user, user_device) tuple.
    For super_admin/admin, always allows access (fleet monitoring).
    """
    return await _check_ownership(device_id, db, current_user)


async def _check_ownership(device_id: str, db: AsyncSession, current_user: User) -> tuple:
    """Internal helper: Check ownership without FastAPI dependency injection."""
    if current_user.role in ("super_admin", "admin"):
        return current_user, None

    result = await db.execute(
        select(UserDevice).where(
            UserDevice.user_id == current_user.id,
            UserDevice.device_id == device_id,
        )
    )
    user_device = result.scalars().first()

    if not user_device:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this device"
        )
    return current_user, user_device


# ============================================================
# Device Authentication (ESP32)
# ============================================================

async def authenticate_device(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_device_key: str = Depends(X_DEVICE_KEY_HEADER),
) -> Device:
    """Validate X-Device-Key header against devices.api_key."""
    if not x_device_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Device-Key header"
        )

    result = await db.execute(select(Device).where(Device.api_key == x_device_key))
    device = result.scalars().first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device API key"
        )

    # Update last_online
    from datetime import datetime, timezone
    device.last_online = datetime.now(timezone.utc)
    await db.commit()

    return device


# ============================================================
# Local User Permission Check
# ============================================================

def check_permission(permission_name: str):
    """Check that the user has the specified permission for the device."""
    async def permission_checker(
        device_id: str,
        db: Annotated[AsyncSession, Depends(get_db)],
        current_user: User = Depends(get_current_user),
    ) -> User:
        # Owners/super_admins always have full permission
        if current_user.role in ("super_admin", "admin"):
            return current_user

        # Check if user is primary owner of the device
        result = await db.execute(
            select(UserDevice).where(
                UserDevice.user_id == current_user.id,
                UserDevice.device_id == device_id,
            )
        )
        user_device = result.scalars().first()

        if not user_device:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this device"
            )

        # Primary owners have all permissions
        if user_device.is_primary_owner:
            return current_user

        # For non-owners, check the device_users permissions table
        from app.models.device import DeviceUser
        result = await db.execute(
            select(DeviceUser).where(
                DeviceUser.device_id == device_id,
                DeviceUser.user_identifier == current_user.email,
            )
        )
        device_user = result.scalars().first()

        if not device_user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User profile not found on this device"
            )

        if not device_user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your access to this device has been deactivated"
            )

        # Check the specific permission
        if not device_user.permissions.get(permission_name, False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"You do not have permission: {permission_name}"
            )

        return current_user

    return permission_checker


# ============================================================
# Utility: Generate API Key
# ============================================================

def generate_api_key() -> str:
    """Generate a 32-character random API key for device authentication."""
    return secrets.token_hex(16)
