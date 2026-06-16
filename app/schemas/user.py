from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional
from enum import Enum
from uuid import UUID

class UserRole(str, Enum):
    owner = "owner"
    user = "user"

class UserBase(BaseModel):
    email: Optional[EmailStr] = None
    role: Optional[UserRole] = UserRole.user

class UserCreate(UserBase):
    email: EmailStr
    password: str

class UserUpdate(UserBase):
    password: Optional[str] = None

class User(UserBase):
    id: UUID
    
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenPayload(BaseModel):
    sub: Optional[str] = None
