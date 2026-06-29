# Phase 3 Implementation Checklist

> **Created:** June 28, 2026
> **Purpose:** Track implementation progress. Tick off each step as completed.
> **Reference:** See `PHASE3_HANDOFF.md` for full implementation details.

---

## Implementation Decisions (June 28, 2026)

| Decision | Choice | Reason |
|----------|--------|--------|
| **Deployment target** | Local Docker first | Test locally before deploying to HuggingFace + Neon |
| **Forgot password** | Stub (200 OK, no email) | No SMTP configured yet. Prevents enumeration. Ready for SMTP later. |
| **neon_db_init.txt** | Update with new migrations | Keeps production deployment ready. Low effort. |
| **DB migrations** | Edit `docker/init.sql` directly | Single source of truth for local + production |
| **Enum columns** | `create_type=False` in SQLAlchemy | DB enums already exist from init.sql, prevents async greenlet errors |
| **Session config** | `expire_on_commit=False` | Prevents MissingGreenlet errors when accessing ORM objects after commit |

---

## Step 1: Database Migrations

### Extend Users Table
- [x] Add `is_active BOOLEAN DEFAULT TRUE` column
- [x] Add `full_name VARCHAR(255)` column
- [x] Add `phone VARCHAR(20)` column
- [x] Add `deactivated_at TIMESTAMP WITH TIME ZONE` column
- [x] Add `last_login_at TIMESTAMP WITH TIME ZONE` column

### Extend Role Enum
- [x] Add `super_admin` to `user_role` enum (with DO $$ BEGIN ... EXCEPTION handling)
- [x] Add `admin` to `user_role` enum (with DO $$ BEGIN ... EXCEPTION handling)

### Add API Key to Devices
- [x] Add `api_key VARCHAR(100)` column to `devices` table (with DO $$ BEGIN ... EXCEPTION handling)

### Create New Tables
- [x] Create `audit_log` table
- [x] Create `device_users` table (local PIN/fingerprint users with JSON permissions)
- [x] Create `device_settings` table
- [x] Create `device_commands` table
- [x] Create indexes on `audit_log`
- [x] Create indexes on `device_commands`

### Seed Data
- [x] Generate bcrypt hash for super_admin password
- [x] Insert super_admin account (`admin@prosteel.com`)

### Environment Variables
- [ ] Add `SMTP_HOST` for email service (forgot password)
- [ ] Add `SMTP_PORT` for email service
- [ ] Add `SMTP_USER` for email service
- [ ] Add `SMTP_PASS` for email service
- [ ] Add `FRONTEND_URL` for password reset link (e.g., `https://your-app.com/reset-password`)

---

## Step 2: SQLAlchemy Models

### Update Existing Models
- [x] Update `User` model: add `is_active`, `full_name`, `phone`, `deactivated_at`, `last_login_at`

### Create New Models
- [x] Create `Device` model (device_id, qr_code, firmware_version, status, api_key, last_online, created_at)
- [x] Create `UserDevice` model (user_id, device_id, is_primary_owner, paired_at)
- [x] Create `DeviceUser` model (device_id, user_identifier, display_name, access_level, permissions JSONB, is_active)
- [x] Create `DeviceSettings` model (device_id, auto_lock_seconds, tamper_sensitivity, etc.)
- [x] Create `DeviceCommand` model (device_id, command, status, issued_by, created_at, executed_at)
- [x] Create `TelemetryLog` model
- [x] Create `SecurityEvent` model
- [x] Create `AuditLog` model (user_id, action, target_type, target_id, details JSONB, ip_address, user_agent)

---

## Step 3: Pydantic Schemas

### User Schemas
- [x] Update `TokenPayload` to include `role`
- [x] Update `UserResponse` to include `role`, `is_active`, `full_name`, `phone`
- [x] Create `ProfileUpdateSchema` (full_name, phone)

### Device Schemas
- [x] Create `DeviceRegisterRequest` (device_id, qr_code, firmware_version)
- [x] Create `DeviceRegisterResponse` (device_id, api_key)
- [x] Create `DevicePairRequest` (device_id)
- [x] Create `DevicePairResponse` (device_id, api_key, paired_at)
- [x] Create `DeviceResponse` (device_id, status, firmware_version, last_online, etc.)
- [x] Create `DeviceStatusResponse` (lock_state, sensors, battery, etc.)
- [x] Create `DeviceSettingsResponse` and `DeviceSettingsUpdate`

### User Management Schemas
- [x] Create `MemberResponse` (user_id, email, full_name, paired_at)
- [x] Create `LocalUserCreateRequest` (user_identifier, display_name, access_level, permissions)
- [x] Create `LocalUserResponse` (id, user_identifier, display_name, access_level, permissions)
- [x] Create `LocalUserPermissionsUpdate` (permissions JSONB)

### Command Schemas
- [x] Create `CommandResponse` (id, command, status, created_at)
- [x] Create `CommandConfirmRequest` (status: "completed" or "failed")

### Telemetry & Events Schemas
- [x] Create `TelemetryRequest` (temperature, humidity, battery_level, lock_state, etc.)
- [x] Create `EventRequest` (event_type, details JSONB)
- [x] Create `PairingEventRequest` (device_id, event_type)

---

## Step 4: Auth & Security Updates

### JWT Updates
- [x] Update `create_access_token()` to include `role` in payload
- [x] Update `get_current_user()` to extract `role` from JWT

### RBAC Dependencies
- [x] Create `require_role(*roles)` dependency — checks `users.role` against allowed roles
- [x] Create `require_ownership(device_id)` dependency — checks user owns the device via `user_devices`
- [x] Create `check_permission(device_id, permission_name)` — checks `device_users.permissions` JSON for local users

### Device Authentication
- [x] Create `authenticate_device()` dependency — validates `X-Device-Key` header against `devices.api_key`
- [x] Create rate limiter for `/events/pairing` endpoint (e.g., 5 requests per minute per IP)

### Auth Endpoints Update
- [x] Update `POST /auth/login` to include `role` in JWT token
- [x] Update `GET /auth/me` to return `role`, `is_active`, `full_name`, `phone`

---

## Step 5: Device Management Endpoints

### Device Registration (Admin)
- [x] `POST /device/register` — admin registers device, generates 32-char API key
- [x] Return `device_id` + `api_key` to admin
- [x] Log action in `audit_log`

### Device Pairing
- [x] `POST /devices/pair` — any authenticated user pairs to device
- [x] Store pending pairing: `{ user_id, device_id, api_key, created_at }`
- [x] Return `api_key` to mobile app
- [x] Verify: device exists, no current owner
- [x] Log action in `audit_log`

### Device List & Details
- [x] `GET /devices` — list user's devices (via `user_devices` join)
- [x] `GET /devices/{id}` — device details (ownership check)
- [x] `GET /devices/{id}/status` — lock state + sensor data (ownership check)

### Device Stats & History
- [x] `GET /devices/{id}/history` — paginated event history
- [x] `GET /devices/{id}/alerts` — security alerts
- [x] `GET /devices/{id}/stats` — activity stats

---

## Step 6: ESP32 Communication Endpoints

### Pairing Event (Unauthenticated)
- [x] `POST /events/pairing` — no auth, rate limited
- [x] Verify: pending pairing exists for this device_id
- [x] Verify: event within 5 minutes of pending request
- [x] Verify: device has no current owner
- [x] Create `user_devices` record with stored user_id
- [x] Return success to ESP32

### Telemetry & Events (Authenticated via X-Device-Key)
- [x] `POST /telemetry` — receive sensor data, authenticate via `X-Device-Key`
- [x] `POST /events` — receive security events, authenticate via `X-Device-Key`
- [x] `POST /devices/{id}/heartbeat` — ESP32 heartbeat, update `last_online`

### Lock/Unlock Commands
- [x] `POST /devices/{id}/unlock` — store command (JWT auth + check `can_lock_unlock` permission)
- [x] `POST /devices/{id}/lock` — store command (JWT auth + check `can_lock_unlock` permission)
- [x] `GET /devices/{id}/commands` — ESP32 polls for pending commands (X-Device-Key auth)
- [x] `POST /devices/{id}/commands/{cmd_id}/confirm` — ESP32 confirms execution (X-Device-Key auth)

---

## Step 7: Backend User Management Endpoints

### Profile Management
- [x] `PUT /users/me` — edit own profile (full_name, phone only, email is immutable)
- [x] `DELETE /users/me` — soft delete own account (BLOCKED if user owns devices → 409 Conflict)
- [x] `POST /auth/forgot-password` — stub returns 200 OK (no email service yet)

### Device Members (Backend Users)
- [x] `GET /devices/{id}/members` — list backend users with access (owner only)
- [x] `DELETE /devices/{id}/members/{user_id}` — remove backend user access (owner only)

---

## Step 8: Local User Management Endpoints

### Local PIN/Fingerprint Users
- [x] `GET /devices/{id}/local-users` — list local users (owner only)
- [x] `POST /devices/{id}/local-users` — add local user with PIN/fingerprint + permissions (owner only)
- [x] `PUT /devices/{id}/local-users/{id}/permissions` — edit permissions (owner only)
- [x] `DELETE /devices/{id}/local-users/{id}` — remove local user (owner only)

---

## Step 9: Router Registration & CORS

### Register Routers
- [x] Register `devices` router in `main.py`
- [x] Register `telemetry` router in `main.py`
- [x] Register `events` router in `main.py`
- [x] Register `members` router in `main.py`
- [x] Register `local_users` router in `main.py`

### CORS Configuration
- [x] Add CORS middleware for admin dashboard (`localhost:5173`)
- [ ] Add CORS for production admin dashboard URL

---

## Step 10: Testing

### Unit Tests — Local Docker (Swagger)
- [x] Test health endpoint → 200 OK
- [x] Test super_admin login → JWT with role
- [x] Test GET /me → returns user with role
- [x] Test device registration (admin) → device_id + api_key returned
- [x] Test device pairing → pending status + api_key
- [ ] Test list devices → returns user's devices
- [ ] Test device status → latest telemetry
- [ ] Test telemetry ingestion (X-Device-Key auth)
- [ ] Test security events (X-Device-Key auth)
- [ ] Test device history
- [ ] Test device alerts
- [ ] Test device stats
- [ ] Test lock/unlock commands
- [ ] Test ESP32 command polling
- [ ] Test command confirmation
- [ ] Test backend members (list/remove)
- [ ] Test local users (add/edit/remove)
- [ ] Test profile edit (full_name, phone)
- [ ] Test soft delete (no devices → success, owns devices → 409)
- [ ] Test forgot password stub → 200 OK
- [ ] Test RBAC: non-admin cannot register device → 403
- [ ] Test ownership check: user cannot access other user's device → 403

### Integration Tests
- [ ] Test full pairing flow: register → pair → events/pairing → ownership created
- [ ] Test lock/unlock flow: app → backend → ESP32 polls → confirms
- [ ] Test telemetry flow: ESP32 → backend → stored in `telemetry_logs`
- [ ] Test event flow: ESP32 → backend → stored in `security_events`

### Production Deployment
- [ ] Run migrations on Neon PostgreSQL
- [ ] Deploy updated backend to HuggingFace Spaces
- [ ] Verify super_admin can login
- [ ] Test all endpoints with JWT
- [ ] Test ESP32 → HuggingFace → Neon flow (if ESP32 available)

---

## Step 11: Documentation Updates

- [ ] Update `RESUME_INSTRUCTIONS.txt` with Phase 3 completion status
- [ ] Update `PROJECT_UNDERSTANDING.md` if needed
- [ ] Update `SCREEN_API_MAP.md` if any endpoints changed

---

## Progress Summary

| Priority | Total Steps | Completed | Remaining |
|----------|-------------|-----------|-----------|
| Step 1: DB Migrations | 19 | 17 | 2 (SMTP env vars) |
| Step 2: SQLAlchemy Models | 9 | 9 | 0 |
| Step 3: Pydantic Schemas | 12 | 12 | 0 |
| Step 4: Auth & Security | 8 | 8 | 0 |
| Step 5: Device Endpoints | 10 | 10 | 0 |
| Step 6: ESP32 Endpoints | 7 | 7 | 0 |
| Step 7: Backend User Mgmt | 5 | 5 | 0 |
| Step 8: Local User Mgmt | 4 | 4 | 0 |
| Step 9: Router & CORS | 6 | 5 | 1 (prod CORS) |
| Step 10: Testing | 19 | 4 | 15 (need manual testing) |
| Step 11: Documentation | 3 | 0 | 3 |
| **TOTAL** | **102** | **77** | **25** |
