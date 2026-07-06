from pydantic import BaseModel, ConfigDict, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime


# ---- Device Registration (Admin) ----

class DeviceRegisterRequest(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    qr_code: Optional[str] = None
    firmware_version: Optional[str] = None


class DeviceRegisterResponse(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    api_key: str
    status: str
    created_at: Optional[datetime] = None


# ---- Device Self-Provisioning (ESP32) ----

class DeviceProvisionRequest(BaseModel):
    device_id: str
    firmware_version: Optional[str] = None


class DeviceProvisionResponse(BaseModel):
    device_id: str
    api_key: str
    status: str


# ---- Device Pairing (User) ----

class DevicePairRequest(BaseModel):
    device_id: str


class DevicePairResponse(BaseModel):
    status: str
    device_id: str
    api_key: str
    is_primary_owner: bool
    paired_at: Optional[datetime] = None


# ---- Device Listing & Details ----

class DeviceResponse(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    firmware_version: Optional[str] = None
    last_online: Optional[datetime] = None
    status: str
    is_primary_owner: bool = False
    paired_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DeviceStatusResponse(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    firmware_version: Optional[str] = None
    last_online: Optional[datetime] = None
    lock_state: Optional[str] = None
    temp: Optional[float] = None
    humidity: Optional[float] = None
    battery_level: Optional[int] = None
    door_status: Optional[bool] = None
    status: str
    wifi_ssid: Optional[str] = None
    wifi_rssi: Optional[int] = None
    wifi_ip: Optional[str] = None
    temp_unit: Optional[str] = 'C'
    setup_complete: bool = False


# ---- Telemetry (ESP32) ----

class TelemetryRequest(BaseModel):
    device_id: str
    temp: Optional[float] = None
    humidity: Optional[float] = None
    battery_level: Optional[int] = None
    door_status: Optional[bool] = None
    lock_state: Optional[str] = None


# ---- Security Events (ESP32) ----

class EventRequest(BaseModel):
    device_id: str
    event_type: str
    method: Optional[str] = None
    user_identifier: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class PairingEventRequest(BaseModel):
    device_id: str
    event_type: str = "pairing_button_press"


# ---- Commands (Lock/Unlock) ----

class UnlockRequest(BaseModel):
    pin_hash: str  # SHA-256 hash of PIN + device_id


class CommandResponse(BaseModel):
    id: int
    device_id: str
    command: str
    pin_hash: Optional[str] = None
    params: Optional[Dict[str, Any]] = None
    status: str
    issued_by: Optional[str] = None
    created_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator('issued_by', mode='before')
    @classmethod
    def convert_issued_by(cls, v):
        if v is not None:
            return str(v)
        return v


class CommandConfirmRequest(BaseModel):
    status: str  # "completed" or "failed"


# ---- Heartbeat ----

class HeartbeatRequest(BaseModel):
    firmware_version: Optional[str] = None
    wifi_ssid: Optional[str] = None
    wifi_rssi: Optional[int] = None
    wifi_ip: Optional[str] = None


# ---- Device History & Alerts ----

class EventLogResponse(BaseModel):
    id: int
    event_type: str
    method: Optional[str] = None
    user_identifier: Optional[str] = None
    user_display_name: Optional[str] = None
    user_access_level: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class HistoryResponse(BaseModel):
    device_id: str
    events: List[EventLogResponse]
    total: int
    limit: int
    offset: int


class DeviceStatsResponse(BaseModel):
    device_id: str
    total_unlocks: int = 0
    total_events: int = 0
    total_tamper_events: int = 0
    days_active: int = 0


# ---- Device Members (Backend Users) ----

class MemberResponse(BaseModel):
    user_id: str
    email: str
    full_name: Optional[str] = None
    is_primary_owner: bool = False
    paired_at: Optional[datetime] = None


# ---- Local Users (PIN/Fingerprint on device) ----

class LocalUserCreateRequest(BaseModel):
    user_identifier: str  # PIN or fingerprint ID
    display_name: Optional[str] = None
    access_level: str = "guest"  # owner, family, guest
    permissions: Optional[Dict[str, bool]] = None


class LocalUserUpdatePermissions(BaseModel):
    permissions: Dict[str, bool]


class LocalUserResponse(BaseModel):
    id: int
    device_id: str
    user_identifier: str
    display_name: Optional[str] = None
    access_level: str
    permissions: Dict[str, bool]
    is_active: bool
    fingerprint_template_id: Optional[int] = None
    has_fingerprint: bool = False
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ---- Device Settings ----

class DeviceSettingsResponse(BaseModel):
    device_id: str
    auto_lock_seconds: int
    tamper_sensitivity: str
    door_alarm_minutes: int
    alarm_volume: int
    alarm_melody: str
    display_brightness: int
    led_behavior: str
    display_preset: str
    temp_unit: str

    model_config = ConfigDict(from_attributes=True)


class DeviceSettingsUpdate(BaseModel):
    auto_lock_seconds: Optional[int] = None
    tamper_sensitivity: Optional[str] = None
    door_alarm_minutes: Optional[int] = None
    alarm_volume: Optional[int] = None
    alarm_melody: Optional[str] = None
    display_brightness: Optional[int] = None
    led_behavior: Optional[str] = None
    display_preset: Optional[str] = None
    temp_unit: Optional[str] = None


# ---- Pending Pairing (internal) ----

class PendingPairing(BaseModel):
    user_id: str
    device_id: str
    api_key: str
    created_at: datetime


# ---- Setup Steps (ESP32 reports setup progress) ----

class SetupStepRequest(BaseModel):
    device_id: str
    step: str  # "pin_changed" or "fp_enrolled"


class EnrollmentRequest(BaseModel):
    device_id: str
    user_identifier: str
    finger_slot: int


# ---- Enroll Fingerprint Command (owner initiates for another user) ----

class EnrollFingerprintCommand(BaseModel):
    user_identifier: str  # email of user to enroll
