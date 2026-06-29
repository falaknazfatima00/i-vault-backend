from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.session import get_db
from app.api.deps import get_current_user, _check_ownership
from app.models.user import User
from app.models.device import UserDevice
from app.schemas.device import MemberResponse

router = APIRouter()


@router.get("/devices/{device_id}/members", response_model=List[MemberResponse])
async def list_device_members(
    *,
    device_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    # Only owners can list members (or admins)
    if not user_device or not user_device.is_primary_owner:
        if user.role not in ("super_admin", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the device owner can list members"
            )

    result = await db.execute(
        select(UserDevice, User)
        .join(User, UserDevice.user_id == User.id)
        .where(UserDevice.device_id == device_id)
    )
    rows = result.all()

    return [
        MemberResponse(
            user_id=str(u.id),
            email=u.email,
            full_name=u.full_name,
            is_primary_owner=ud.is_primary_owner,
            paired_at=ud.paired_at,
        )
        for ud, u in rows
    ]


@router.delete("/devices/{device_id}/members/{user_id}")
async def remove_device_member(
    *,
    device_id: str,
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    user, user_device = await _check_ownership(device_id, db, current_user)

    # Only owners can remove members (or admins)
    if not user_device or not user_device.is_primary_owner:
        if user.role not in ("super_admin", "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the device owner can remove members"
            )

    # Can't remove yourself
    if user_id == str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove yourself. Use DELETE /users/me instead."
        )

    result = await db.execute(
        select(UserDevice).where(
            UserDevice.device_id == device_id,
            UserDevice.user_id == user_id,
        )
    )
    member = result.scalars().first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    # Can't remove the primary owner
    if member.is_primary_owner:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove the primary owner"
        )

    await db.delete(member)
    await db.commit()

    return {"status": "removed", "user_id": user_id}
