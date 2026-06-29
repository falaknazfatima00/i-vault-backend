import uuid
from sqlalchemy import Column, String, Enum, DateTime, Boolean, func
from sqlalchemy.dialects.postgresql import UUID
from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, index=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum('owner', 'user', 'super_admin', 'admin', name='user_role', create_type=False), default='user')
    is_active = Column(Boolean, default=True)
    full_name = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=True)
    deactivated_at = Column(DateTime(timezone=True), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())
