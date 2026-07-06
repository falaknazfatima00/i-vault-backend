from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Enum, Text, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.db.session import Base


class Device(Base):
    __tablename__ = "devices"

    device_id = Column(String(50), primary_key=True)
    device_name = Column(String(100), nullable=True)
    qr_code = Column(String(100), nullable=True)
    api_key = Column(String(100), nullable=True, unique=True, index=True)
    firmware_version = Column(String(20), nullable=True)
    last_online = Column(DateTime(timezone=True), nullable=True)
    status = Column(Enum('active', 'offline', 'maintenance', name='device_status', create_type=False), default='active')
    wifi_ssid = Column(String(100), nullable=True)
    wifi_rssi = Column(Integer, nullable=True)
    wifi_ip = Column(String(45), nullable=True)
    setup_complete = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())


class UserDevice(Base):
    __tablename__ = "user_devices"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    device_id = Column(String(50), ForeignKey("devices.device_id", ondelete="CASCADE"), primary_key=True)
    is_primary_owner = Column(Boolean, default=False)
    paired_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())


class DeviceUser(Base):
    __tablename__ = "device_users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(50), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False, index=True)
    user_identifier = Column(String(50), nullable=False)
    display_name = Column(String(100), nullable=True)
    access_level = Column(String(20), default='guest')  # owner, family, guest
    permissions = Column(JSONB, default={"can_lock_unlock": True, "can_view_history": True, "can_view_alerts": True, "can_manage_settings": False})
    is_active = Column(Boolean, default=True)
    fingerprint_template_id = Column(Integer, nullable=True)
    has_fingerprint = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())


class DeviceSettings(Base):
    __tablename__ = "device_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(50), ForeignKey("devices.device_id", ondelete="CASCADE"), unique=True, nullable=False)
    auto_lock_seconds = Column(Integer, default=300)
    tamper_sensitivity = Column(String(10), default='medium')
    door_alarm_minutes = Column(Integer, default=5)
    alarm_volume = Column(Integer, default=70)
    alarm_melody = Column(String(50), default='standard_siren')
    display_brightness = Column(Integer, default=3)
    led_behavior = Column(String(20), default='on_access_only')
    display_preset = Column(String(20), default='display_all')
    temp_unit = Column(String(1), default='C')
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())
    updated_at = Column(DateTime(timezone=True), server_default=func.current_timestamp(), onupdate=func.current_timestamp())


class DeviceCommand(Base):
    __tablename__ = "device_commands"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(50), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False, index=True)
    command = Column(String(20), nullable=False)  # lock, unlock, enroll_fingerprint
    pin_hash = Column(String(64), nullable=True)  # SHA-256 hash for PIN verification
    params = Column(JSONB, nullable=True)  # command-specific parameters (e.g., user_identifier for enroll)
    status = Column(String(20), default='pending')  # pending, completed, failed
    issued_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())
    executed_at = Column(DateTime(timezone=True), nullable=True)
