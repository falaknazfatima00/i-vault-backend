from datetime import timedelta
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime, timezone

from app.core import security
from app.core.config import settings
from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.user import User as UserModel
from app.schemas.user import User as UserSchema, UserCreate, Token, ProfileUpdate

router = APIRouter()


@router.get("/me", response_model=UserSchema)
async def read_user_me(
    current_user: UserModel = Depends(get_current_user),
) -> Any:
    return current_user


@router.get("/users/by-email/{email}")
async def get_user_by_email(
    *,
    email: str,
    db: AsyncSession = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
) -> Any:
    """Look up a registered user by email. Used for adding users to a device."""
    result = await db.execute(select(UserModel).where(UserModel.email == email))
    user = result.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No user found with this email"
        )
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
    }


@router.post("/signup", response_model=UserSchema)
async def create_user(
    *,
    db: AsyncSession = Depends(get_db),
    user_in: UserCreate
) -> Any:
    result = await db.execute(select(UserModel).where(UserModel.email == user_in.email))
    user = result.scalars().first()
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this username already exists in the system.",
        )

    db_obj = UserModel(
        email=user_in.email,
        password_hash=security.get_password_hash(user_in.password),
        role=user_in.role,
    )
    db.add(db_obj)
    await db.commit()
    await db.refresh(db_obj)
    return db_obj


@router.post("/login", response_model=Token)
async def login_access_token(
    db: AsyncSession = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    result = await db.execute(select(UserModel).where(UserModel.email == form_data.username))
    user = result.scalars().first()

    if not user or not security.verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect email or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")

    # Capture before commit (commit expires ORM objects)
    user_id = user.id
    user_role = user.role

    from sqlalchemy import update as sa_update
    await db.execute(
        sa_update(UserModel).where(UserModel.id == user_id).values(last_login_at=datetime.now(timezone.utc))
    )
    await db.commit()

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return {
        "access_token": security.create_access_token(
            user_id, role=user_role, expires_delta=access_token_expires
        ),
        "token_type": "bearer",
    }


@router.put("/me", response_model=UserSchema)
async def update_user_me(
    *,
    db: AsyncSession = Depends(get_db),
    profile_in: ProfileUpdate,
    current_user: UserModel = Depends(get_current_user),
) -> Any:
    """Edit own profile. Email is immutable."""
    if profile_in.full_name is not None:
        current_user.full_name = profile_in.full_name
    if profile_in.phone is not None:
        current_user.phone = profile_in.phone
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.delete("/me")
async def delete_user_me(
    *,
    db: AsyncSession = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
) -> Any:
    """Soft delete own account. Blocked if user owns devices."""
    from app.models.device import UserDevice
    from sqlalchemy.future import select as sel

    result = await db.execute(
        sel(UserDevice).where(
            UserDevice.user_id == current_user.id,
            UserDevice.is_primary_owner == True,
        )
    )
    if result.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transfer ownership of your devices before deleting your account"
        )

    current_user.is_active = False
    current_user.deactivated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "deactivated"}


@router.post("/forgot-password")
async def forgot_password(
    *,
    db: AsyncSession = Depends(get_db),
    email: str,
) -> Any:
    """Stub: Always returns 200 OK to prevent email enumeration.
    When SMTP is configured, send actual reset email here.
    """
    # TODO: Implement actual email sending when SMTP is configured
    return {"message": "If the email exists, a reset link has been sent."}
