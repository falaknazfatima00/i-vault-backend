from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey, Numeric, func
from app.db.session import Base


class TelemetryLog(Base):
    __tablename__ = "telemetry_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(50), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False, index=True)
    temp = Column(Numeric(5, 2), nullable=True)
    humidity = Column(Numeric(5, 2), nullable=True)
    battery_level = Column(Integer, nullable=True)
    door_status = Column(Boolean, nullable=True)
    lock_state = Column(String(20), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.current_timestamp())
