from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB, ENUM as PG_ENUM
from app.db.session import Base

event_type_enum = PG_ENUM(
    "unlock", "tamper", "lock_fail", "pairing_button_press", "door_open", "door_close",
    "tamper_alert", "door_opened", "door_closed", "failed_access", "owner_transfer",
    name="event_type", create_type=False
)

unlock_method_enum = PG_ENUM(
    "fingerprint", "pin", "key", "app",
    "app_command", "pin_entry", "biometrics", "pairing_mode", "reed_switch", "vibration_sensor",
    name="unlock_method", create_type=False
)


class SecurityEvent(Base):
    __tablename__ = "security_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(50), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(event_type_enum, nullable=False)
    method = Column(unlock_method_enum, nullable=True)
    user_identifier = Column(String(50), nullable=True)
    details = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())
