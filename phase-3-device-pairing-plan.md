# Phase 3: Device Pairing & Backend Endpoints — Implementation Plan

> **Date:** June 28, 2026
> **Status:** Ready to Implement (Next Session)

---

## 1. Objective

Implement the backend API endpoints required for:
- Device pairing (user claims ownership of a safe)
- Telemetry ingestion (ESP32 sends sensor data)
- Security event logging (ESP32 sends access/tamper events)
- Device status retrieval (mobile app reads latest state)

---

## 2. Architecture

### Testing Flow (Local):
```
ESP32 (home WiFi) → http://192.168.1.x:8000 → FastAPI (Docker) → PostgreSQL (Docker)
```

### Production Flow:
```
ESP32 (home WiFi) → https://your-app.huggingface.co → FastAPI (HuggingFace) → Neon PostgreSQL
Mobile App → https://your-app.huggingface.co → FastAPI → Neon PostgreSQL
```

### How to Switch Environments:
Change ONE line in firmware `config.h`:
```cpp
// LOCAL TESTING:
#define API_HOST "192.168.1.100"  // Your PC's local IP

// PRODUCTION:
#define API_HOST "your-app.huggingface.co"
```

---

## 3. Database Schema (PostgreSQL)

### `devices` table
```sql
CREATE TABLE devices (
    device_id VARCHAR(50) PRIMARY KEY,
    device_name VARCHAR(100),
    firmware_version VARCHAR(20),
    last_online TIMESTAMP DEFAULT NOW(),
    status VARCHAR(20) DEFAULT 'active'
);
```

### `user_devices` table
```sql
CREATE TABLE user_devices (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    is_primary_owner BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(user_id, device_id)
);
```

### `telemetry_logs` table
```sql
CREATE TABLE telemetry_logs (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    temp DECIMAL(5,2),
    humidity DECIMAL(5,2),
    battery_level INT,
    door_status BOOLEAN,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### `security_events` table
```sql
CREATE TABLE security_events (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    event_type VARCHAR(20),
    method VARCHAR(20),
    user_identifier VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);
```

---

## 4. API Endpoints

### 4.1 Device Registration (Admin)
```
POST /api/v1/device/register
Authorization: Bearer <jwt_token>

Body:
{
    "device_id": "SAFE-001",
    "device_name": "My Safe"
}

Response 201:
{
    "device_id": "SAFE-001",
    "device_name": "My Safe",
    "status": "active",
    "created_at": "2026-06-28T10:00:00Z"
}
```

### 4.2 Device Pairing (User)
```
POST /api/v1/devices/pair
Authorization: Bearer <jwt_token>

Body:
{
    "device_id": "SAFE-001"
}

Response 200:
{
    "status": "paired",
    "device_id": "SAFE-001",
    "is_primary_owner": true
}

Errors:
- 404: Device not found
- 409: Device already has an owner
- 403: Not authenticated
```

### 4.3 Telemetry Ingestion (ESP32)
```
POST /api/v1/telemetry

Body:
{
    "device_id": "SAFE-001",
    "temp": 28.5,
    "humidity": 65.0,
    "battery_level": 87,
    "door_status": false
}

Response 201:
{
    "status": "recorded",
    "id": 12345
}
```

### 4.4 Security Events (ESP32)
```
POST /api/v1/events

Body:
{
    "device_id": "SAFE-001",
    "event_type": "unlock",
    "method": "fingerprint",
    "user_identifier": "finger_1"
}

Response 201:
{
    "status": "recorded",
    "id": 67890
}

Event Types:
- "unlock" — Successful access
- "tamper" — Vibration/tamper alarm
- "lock_fail" — Failed unlock attempt
- "pairing_button_press" — Physical pairing confirmation
- "door_open" — Door opened
- "door_close" — Door closed

Methods:
- "fingerprint" — R307 fingerprint sensor
- "pin" — Keypad PIN entry
- "key" — Physical key (future)
- "app" — Mobile app remote unlock
```

### 4.5 Device Status (Mobile App)
```
GET /api/v1/devices/{device_id}/status
Authorization: Bearer <jwt_token>

Response 200:
{
    "device_id": "SAFE-001",
    "device_name": "My Safe",
    "temp": 28.5,
    "humidity": 65.0,
    "battery_level": 87,
    "door_status": false,
    "last_online": "2026-06-28T10:30:00Z",
    "firmware_version": "2.0.0"
}

Errors:
- 404: Device not found
- 403: User not linked to this device
```

### 4.6 Device Event History (Mobile App)
```
GET /api/v1/devices/{device_id}/history?limit=50&offset=0
Authorization: Bearer <jwt_token>

Response 200:
{
    "device_id": "SAFE-001",
    "events": [
        {
            "id": 1,
            "event_type": "unlock",
            "method": "fingerprint",
            "user_identifier": "finger_1",
            "created_at": "2026-06-28T10:30:00Z"
        },
        ...
    ],
    "total": 150,
    "limit": 50,
    "offset": 0
}
```

### 4.7 Device Heartbeat (ESP32)
```
POST /api/v1/devices/{device_id}/heartbeat

Body:
{
    "firmware": "2.0.0"
}

Response 200:
{
    "status": "ok"
}
```

---

## 5. Device Pairing Flow (7-Phase Bridge)

```
┌─────────────────────────────────────────────────────────────────┐
│  PHASE A: User scans QR code on safe                           │
│           → Extracts device_id = "SAFE-001"                    │
├─────────────────────────────────────────────────────────────────┤
│  PHASE B: App calls POST /devices/pair                         │
│           → Backend verifies device exists, no owner           │
├─────────────────────────────────────────────────────────────────┤
│  PHASE C: User presses BOOT button (GPIO 0) on ESP32           │
│           → Physical confirmation of ownership                 │
├─────────────────────────────────────────────────────────────────┤
│  PHASE D: ESP32 sends pairing event to backend                 │
│           → POST /api/v1/events                                │
│           → { "event_type": "pairing_button_press" }           │
├─────────────────────────────────────────────────────────────────┤
│  PHASE E: Backend verifies                                     │
│           → Check: pairing event received within last 5 min?   │
│           → Check: device has no current owner?                │
├─────────────────────────────────────────────────────────────────┤
│  PHASE F: Backend creates ownership record                     │
│           → INSERT INTO user_devices                           │
│           → is_primary_owner = True                            │
├─────────────────────────────────────────────────────────────────┤
│  PHASE G: Mobile app confirms pairing                          │
│           → Device appears in user's dashboard                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 6. Files to Create/Modify

| # | File | Purpose |
|---|------|---------|
| 1 | `app/models/device.py` | Device, UserDevice, TelemetryLog, SecurityEvent SQLAlchemy models |
| 2 | `app/schemas/device.py` | Pydantic schemas for request/response |
| 3 | `app/api/v1/endpoints/devices.py` | Pairing, status, listing, heartbeat endpoints |
| 4 | `app/api/v1/endpoints/telemetry.py` | Receive sensor data from ESP32 |
| 5 | `app/api/v1/endpoints/events.py` | Receive security events from ESP32 |
| 6 | `app/main.py` | Register new routers |
| 7 | `neon_db_init.txt` | SQL to create tables on Neon (updated) |

---

## 7. Implementation Order

```
Step 1: Create models (app/models/device.py)
        ↓
Step 2: Create schemas (app/schemas/device.py)
        ↓
Step 3: Create endpoints (devices.py, telemetry.py, events.py)
        ↓
Step 4: Update main.py router
        ↓
Step 5: Test locally with Docker Compose
        ↓
Step 6: Deploy to HuggingFace + Neon
        ↓
Step 7: Update firmware API_HOST and test end-to-end
```

---

## 8. Security Rules

| Rule | Description |
|------|-------------|
| One Owner | Each device can only have ONE `is_primary_owner=True` |
| JWT Required | All pairing/status endpoints require valid token |
| Device Must Exist | Cannot pair with non-registered device |
| No Double Pair | Cannot pair if device already has an owner |
| Ownership Check | Users can only query their own devices |

---

## 9. Testing Checklist

### Local Testing (Docker Compose):
- [ ] Create tables in local PostgreSQL
- [ ] Register a test device (POST /device/register)
- [ ] Pair user to device (POST /devices/pair)
- [ ] Send telemetry from ESP32 (POST /telemetry)
- [ ] Send security event from ESP32 (POST /events)
- [ ] Get device status from mobile app (GET /devices/{id}/status)
- [ ] Get event history (GET /devices/{id}/history)
- [ ] Verify ownership check (403 for unauthorized users)

### Production Testing (HuggingFace + Neon):
- [ ] Deploy updated backend to HuggingFace
- [ ] Create tables on Neon database
- [ ] Update firmware API_HOST to HuggingFace URL
- [ ] Flash firmware to ESP32
- [ ] Test end-to-end: ESP32 → HuggingFace → Neon
- [ ] Test mobile app → HuggingFace → Neon

---

## 10. Notes

- **HTTP mode** is used for Phase 3 (no MQTT/Azure required)
- **Mosquitto** (local MQTT broker) can be added later for testing
- **Azure IoT Hub** is Phase 4+ (production deployment)
- **Local testing** uses Docker Compose (FastAPI + PostgreSQL)
- **Production** uses HuggingFace + Neon (free tier)
