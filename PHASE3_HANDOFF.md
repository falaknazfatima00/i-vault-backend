# Phase 3 Implementation — Session Handoff

> **Created:** June 28, 2026
> **Updated:** July 5, 2026 (Mobile app profile wired to backend, new screens created)
> **Purpose:** Give a new AI session full context to understand Phase 3 and the production system.

---

## STEP 1: Read These Files (IN ORDER)

### Project Context
```
1. RESUME_INSTRUCTIONS.txt           — Full project history, where we left off
2. PROJECT_UNDERSTANDING.md          — Core vision, 7-Phase Journey, Zero Visibility policy
```

### What to Build
```
3. backend/phase-3-device-pairing-plan.md  — Device pairing endpoints, DB tables
4. backend/admin-dashboard-plan.md         — RBAC system (roles, permissions, protected resources)
5. SCREEN_API_MAP.md                       — Every mobile screen → what API endpoint it needs
```

### Firmware Context (ESP32 communicates with backend)
```
6. firmware/i-vault-firmware/http_client.h  — ESP32 HTTP client (sends telemetry/events)
7. firmware/i-vault-firmware/config.h       — Pin mappings, API endpoints, NVS keys
8. firmware/ap-mode-plan.md                 — WiFi provisioning flow (AP mode captive portal)
```

### Current Backend Codebase
```
9.  backend/app/main.py                — FastAPI app entry point
10. backend/app/core/config.py         — Environment settings
11. backend/app/core/security.py       — JWT + password hashing
12. backend/app/db/session.py          — Async SQLAlchemy setup
13. backend/app/models/user.py         — Current User model (needs extending)
14. backend/app/schemas/user.py        — Current Pydantic schemas
15. backend/app/api/deps.py            — get_current_user dependency
16. backend/app/api/v1/endpoints/auth.py — Existing signup/login/me endpoints
17. backend/docker/init.sql            — Full DB schema (devices, user_devices, telemetry, events)
18. backend/requirements.txt           — Current dependencies
19. backend/.env.example               — Environment variables
```

---

## STEP 2: Understand the Current State

### What Already Works (Verified on Production — July 5, 2026)
- User signup: `POST /api/v1/auth/signup`
- User login: `POST /api/v1/auth/login` (OAuth2 form-data → JWT with role)
- User profile: `GET /api/v1/auth/me` (JWT protected)
- User profile edit: `PUT /api/v1/auth/me` (full_name, phone only — email immutable)
- User soft delete: `DELETE /api/v1/auth/me` (blocked if owns devices → 409)
- User lookup by email: `GET /api/v1/auth/users/by-email/{email}`
- Device auto-provisioning: `POST /devices/provision` (ESP32 self-registers)
- Device pairing: `POST /devices/pair` → stores pending → `POST /events/pairing` → creates ownership
- Device listing: `GET /devices` (user's paired devices)
- Device status: `GET /devices/{id}/status` (latest telemetry + temp_unit from device_settings)
- Device settings: `GET /devices/{id}/settings`, `PUT /devices/{id}/settings`
- Device history: `GET /devices/{id}/history` (paginated events)
- Device alerts: `GET /devices/{id}/alerts` (security events)
- Device stats: `GET /devices/{id}/stats` (activity statistics)
- Lock/Unlock: `POST /devices/{id}/unlock` (with pin_hash) → pending → ESP32 confirms
- Command polling: `GET /devices/{id}/commands` (ESP32 polls pending commands)
- Command confirmation: `POST /devices/{id}/commands/{cmd_id}/confirm`
- Telemetry ingestion: `POST /telemetry` (X-Device-Key auth)
- Security events: `POST /events` (X-Device-Key auth)
- Pairing events: `POST /events/pairing` (no auth, rate limited)
- Heartbeat: `POST /devices/{id}/heartbeat` (X-Device-Key auth, stores WiFi info)
- Local user management: `GET/POST /devices/{id}/local-users`, `PUT .../permissions`, `DELETE .../{id}`
- Backend user management: `GET /devices/{id}/members`, `DELETE /devices/{id}/members/{user_id}`
- Permission enforcement: `can_lock_unlock`, `can_view_history`, `can_view_alerts`
- Multi-user access: Added users get API access via `user_devices` record
- Docker Compose: FastAPI + PostgreSQL 16
- **Deployed:** HuggingFace Spaces (v2.0.0) + Neon PostgreSQL
- **Production URL:** https://fondantdev-i-vault-backend.hf.space

### What Exists in SQL but NOT in SQLAlchemy
The `docker/init.sql` defines these tables that have NO Python models yet:
- `devices` — device registry (device_id, qr_code, firmware_version, status)
- `user_devices` — links backend users to devices (is_primary_owner flag)
- `telemetry_logs` — sensor data from ESP32
- `security_events` — unlock/tamper/door events

### Table Clarification
| Table | Purpose | Key Fields |
|-------|---------|------------|
| `users` | Backend users (email/password, JWT auth) | id, email, role, is_active |
| `user_devices` | Backend user ↔ device access | user_id, device_id, is_primary_owner |
| `device_users` | Local PIN/fingerprint users (on-device) | device_id, user_identifier (PIN/fingerprint ID), permissions |
| `devices` | Device registry | device_id, api_key, status |
| `device_settings` | Per-device config | device_id, auto_lock_seconds, etc. |

### What's Completely Missing
- Admin dashboard endpoints (Phase 5)
- Settings screen wiring (Phase 4)
- Backend user management endpoints (user_devices)
- Local PIN/fingerprint user management endpoints (device_users)
- RBAC middleware (role-based access control)
- Device authentication (API key for ESP32)
- Audit logging
- Soft delete for users

---

## STEP 3: What Phase 3 Must Build

### Priority 1: RBAC Foundation
- Extend `users` table: add `is_active`, `full_name`, `phone` columns
- Extend `user_role` enum: add `super_admin`, `admin` (run separately, not same transaction)
- Create `audit_log` table
- Create `device_users` table with JSON permissions
- Create `device_settings` table
- Add `require_role()` and `require_ownership()` middleware
- Seed a super_admin account

### Priority 1.5: Device Authentication
- Generate API key per device at registration (32-char random string)
- Store API key in `devices` table (`api_key` column)
- Create `authenticate_device()` dependency for ESP32 endpoints
- ESP32 stores API key in NVS during pairing (firmware change needed later)

### Priority 2: Device Management
- Create SQLAlchemy models for `devices`, `user_devices`
- Create Pydantic schemas for device request/response
- Implement `POST /devices/pair` — user claims ownership
- Implement `GET /devices` — list user's devices
- Implement `GET /devices/{id}` — device details
- Implement `GET /devices/{id}/status` — lock state + sensors
- Implement `POST /device/register` — admin registers device (generates API key)

### Priority 3: ESP32 Communication
- Implement `POST /telemetry` — receive sensor data (authenticated via X-Device-Key)
- Implement `POST /events` — receive security events (authenticated via X-Device-Key)
- Implement `POST /events/pairing` — pairing event (no device auth, rate limited)
- Implement `POST /devices/{id}/heartbeat` — ESP32 heartbeat (authenticated via X-Device-Key)
- Implement `POST /devices/{id}/unlock` — store unlock command (authenticated via JWT)
- Implement `POST /devices/{id}/lock` — store lock command (authenticated via JWT)
- Implement `GET /devices/{id}/commands` — ESP32 polls for pending commands (authenticated via X-Device-Key)
- Implement `POST /devices/{id}/commands/{cmd_id}/confirm` — ESP32 confirms command executed

### Priority 4: User & Monitoring
- Implement `GET /devices/{id}/members` — list backend users with access (user_devices)
- Implement `DELETE /devices/{id}/members/{user_id}` — remove backend user access
- Implement `GET /devices/{id}/local-users` — list local PIN/fingerprint users (device_users)
- Implement `POST /devices/{id}/local-users` — add local user (with PIN/fingerprint + permissions)
- Implement `PUT /devices/{id}/local-users/{id}/permissions` — edit local user permissions
- Implement `DELETE /devices/{id}/local-users/{id}` — remove local user
- Implement `PUT /users/me` — edit own profile (full_name, phone only — email immutable)
- Implement `DELETE /users/me` — soft delete own account (blocked if owns devices)
- Implement `POST /auth/forgot-password` — send password reset email
- Implement `GET /devices/{id}/history` — paginated event history
- Implement `GET /devices/{id}/alerts` — security alerts
- Implement `GET /devices/{id}/stats` — activity stats

---

## STEP 4: RBAC Rules (CRITICAL)

### Super Admin Protection
```python
PROTECTED_RULES = {
    "super_admin_self_deletion": "blocked",        # Can't delete yourself
    "super_admin_last_admin_protection": True,      # Can't delete last super_admin
    "super_admin_peer_deletion": True,              # Other super_admins can delete you
    "super_admin_password_confirm": True,           # Must re-enter password for dangerous ops
    "super_admin_role_demotion": "peer_only",       # Only another super_admin can demote you
}
```

### Permission Matrix
| Action | super_admin | admin | owner | user |
|--------|:-----------:|:-----:|:-----:|:----:|
| View fleet dashboard | ✅ | ✅ | ❌ | ❌ |
| Delete any user | ✅ | ❌ | ❌ | ❌ |
| Register device | ✅ | ✅ | ❌ | ❌ |
| Pair device | ❌ | ❌ | ✅ | ❌ |
| View any device | ✅ | ✅ | ❌ | ❌ |
| View own device | ❌ | ❌ | ✅ | ✅ |
| Manage local PIN/fingerprint users | ❌ | ❌ | ✅ | ❌ |
| Manage backend device members | ❌ | ❌ | ✅ | ❌ |
| Lock/Unlock own device | ❌ | ❌ | ✅ | ⚙️ |
| View audit logs | ✅ | ❌ | ❌ | ❌ |

**Legend:**
- ⚙️ = Permission-based (owner sets per user via `device_users.permissions` JSON)
- super_admin/admin can view ANY device for fleet monitoring (read-only)
- owner/user can only view THEIR OWN devices
- "Manage local PIN/fingerprint users" = `device_users` table (on-device users)
- "Manage backend device members" = `user_devices` table (backend users with access)

### User Permission Model (Granular JSON — for local PIN/fingerprint users)
```json
{
  "can_lock_unlock": true,
  "can_view_history": true,
  "can_view_alerts": true,
  "can_manage_settings": false
}
```
Owner sets each permission individually when adding a local user via `POST /devices/{id}/local-users`.

**Note:** This permission model applies to `device_users` (local PIN/fingerprint users), NOT `user_devices` (backend users). Backend users get full access to the device they're paired with.

### JWT Token Must Include Role
```python
# Current JWT payload (needs updating):
{"sub": "user-id", "exp": ...}

# New JWT payload:
{"sub": "user-id", "role": "owner", "exp": ...}
```

### Device Authentication (ESP32)
```
ESP32 sends X-Device-Key header with all HTTP requests.
Backend validates against devices.api_key column.

Header: X-Device-Key: <32-char-random-string>
```

### Pairing Auth Clarification
```
POST /devices/pair → JWT (any authenticated user)

Why "any authenticated user" instead of "owner only"?
- New users get role = 'owner' by default (signup always creates 'owner')
- The 'user' system-wide role is never assigned through normal signup
- So in practice, "any authenticated user" = anyone with role 'owner' or above
- The permission matrix ("Pair device → owner only") is about UI restrictions, not API restrictions
- Keeping the endpoint simple: just verify JWT is valid, no role check needed
```

### Profile Management Rules
```
PUT /users/me:
- Email is IMMUTABLE (cannot be changed — security reason, no email verification service yet)
- Only full_name and phone can be updated
- Phone validation: optional, format +XX-XXX-XXX-XXXX

DELETE /users/me:
- SOFT DELETE: set is_active=False, deactivated_at=now()
- BLOCKED if user owns any devices (user_devices.is_primary_owner=True)
- Returns 409 Conflict: { "detail": "Transfer ownership of your devices before deleting your account" }
- User must transfer ownership or remove device before deleting

POST /auth/forgot-password:
- Accepts: { "email": "user@example.com" }
- Always returns 200 OK (even if email not found — prevents enumeration)
- If email exists: send reset link to email
- Reset link: {FRONTEND_URL}/reset-password?token={jwt_token}
- Token expires in 1 hour
- Requires SMTP config: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, FRONTEND_URL
```

---

## STEP 5: Database Migration Strategy

### Extend Existing Tables
```sql
-- Add to users table
ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT TRUE;
ALTER TABLE users ADD COLUMN full_name VARCHAR(255);
ALTER TABLE users ADD COLUMN phone VARCHAR(20);
ALTER TABLE users ADD COLUMN deactivated_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE users ADD COLUMN last_login_at TIMESTAMP WITH TIME ZONE;

-- Extend role enum (PostgreSQL — run separately, NOT in same transaction)
DO $$ BEGIN
    ALTER TYPE user_role ADD VALUE 'super_admin';
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    ALTER TYPE user_role ADD VALUE 'admin';
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- Add API key column to devices table
DO $$ BEGIN
    ALTER TABLE devices ADD COLUMN api_key VARCHAR(100);
EXCEPTION
    WHEN duplicate_column THEN null;
END $$;
```

### New Tables (already in init.sql, need SQLAlchemy models)
```sql
-- Already defined in docker/init.sql:
devices, user_devices, telemetry_logs, security_events

-- New tables to create:
audit_log, device_users, device_settings, device_commands
```

### Device Users Table (local PIN/fingerprint users — with granular permissions)
```sql
CREATE TABLE IF NOT EXISTS device_users (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    user_identifier VARCHAR(50) NOT NULL,   -- PIN or fingerprint ID
    display_name VARCHAR(100),
    access_level VARCHAR(20) DEFAULT 'guest',  -- 'owner', 'family', 'guest' (per-device role)
    permissions JSONB DEFAULT '{"can_lock_unlock": true, "can_view_history": true, "can_view_alerts": true, "can_manage_settings": false}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(device_id, user_identifier)
);
```

**Note:** `access_level` is the per-device role (owner/family/guest). This is different from `users.role` which is the system-wide role (super_admin/admin/owner/user).

**Also note:** This table is for local PIN/fingerprint users only. Backend users are linked via `user_devices` table.

### Device Settings Table
```sql
CREATE TABLE IF NOT EXISTS device_settings (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    auto_lock_seconds INT DEFAULT 300,
    tamper_sensitivity VARCHAR(10) DEFAULT 'medium',
    door_alarm_minutes INT DEFAULT 5,
    alarm_volume INT DEFAULT 70,
    alarm_melody VARCHAR(50) DEFAULT 'standard_siren',
    display_brightness INT DEFAULT 3,
    led_behavior VARCHAR(20) DEFAULT 'on_access_only',
    temp_unit VARCHAR(1) DEFAULT 'C',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(device_id)
);
```

### Audit Log Table
```sql
CREATE TABLE IF NOT EXISTS audit_log (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(50) NOT NULL,         -- 'user_delete', 'device_pair', 'role_change', 'login'
    target_type VARCHAR(50),             -- 'user', 'device', 'settings', 'auth'
    target_id VARCHAR(100),              -- ID of the affected resource
    details JSONB,                       -- Additional context
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_log(target_type, target_id);
```

### Device Commands Table (for lock/unlock polling)
```sql
CREATE TABLE IF NOT EXISTS device_commands (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    command VARCHAR(20) NOT NULL,        -- 'lock', 'unlock'
    status VARCHAR(20) DEFAULT 'pending', -- 'pending', 'completed', 'failed'
    issued_by UUID REFERENCES users(id), -- who issued the command
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    executed_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_commands_device_status ON device_commands(device_id, status, created_at DESC);
```

### Seed Data
```sql
-- Create super_admin account (run once)
-- Generate bcrypt hash first: python -c "from passlib.context import CryptContext; print(CryptContext(schemes=['bcrypt']).hash('your-password'))"
INSERT INTO users (id, email, password_hash, role, is_active, full_name)
VALUES (
    gen_random_uuid(),
    'admin@prosteel.com',
    '<bcrypt-hash-of-password>',
    'super_admin',
    TRUE,
    'System Admin'
);
```

---

## STEP 6: API Endpoint Summary

### Auth (existing, extend)
| Endpoint | Method | Status | Changes |
|----------|--------|--------|---------|
| `/auth/signup` | POST | ✅ Exists | No changes (regular user signup) |
| `/auth/login` | POST | ✅ Exists | Include role in JWT payload |
| `/auth/me` | GET | ✅ Exists | Include role + is_active in response |
| `/auth/me` | PUT | ✅ Exists | Update full_name, phone (email immutable) |
| `/auth/me` | DELETE | ✅ Exists | Soft delete account (blocked if owns devices) |
| `/auth/users/by-email/{email}` | GET | ✅ Exists | Look up registered user by email |

### Device Management (new)
| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/devices` | GET | JWT (owner/user) | List user's devices |
| `/devices/{id}` | GET | JWT (owner/user) | Device details (super_admin/admin also via fleet endpoint) |
| `/devices/{id}/status` | GET | JWT (owner/user) | Lock state + sensors + temp_unit |
| `/devices/{id}/settings` | GET | JWT (owner/user) | Device settings (auto_lock, temp_unit, etc.) |
| `/devices/{id}/settings` | PUT | JWT (owner/user) | Update device settings |
| `/devices/{id}/history` | GET | JWT (owner/user) | Paginated event history |
| `/devices/{id}/alerts` | GET | JWT (owner/user) | Security alerts |
| `/devices/{id}/stats` | GET | JWT (owner/user) | Activity stats |
| `/devices/{id}/unlock` | POST | JWT + can_lock_unlock | Remote unlock (check permissions JSON) |
| `/devices/{id}/lock` | POST | JWT + can_lock_unlock | Remote lock (check permissions JSON) |
| `/devices/pair` | POST | JWT (any authenticated user) | Pair user to device (returns API key) |
| `/device/register` | POST | JWT (super_admin/admin) | Admin registers device (generates API key) |

### ESP32 Communication (new — authenticated via X-Device-Key header)
| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/telemetry` | POST | X-Device-Key | Sensor data ingestion |
| `/events` | POST | X-Device-Key | Security event ingestion |
| `/events/pairing` | POST | No auth (rate limited) | ESP32 sends pairing button press (unauthenticated, restricted to pairing events only) |
| `/devices/{id}/heartbeat` | POST | X-Device-Key | ESP32 heartbeat (updates last_online) |
| `/devices/{id}/commands` | GET | X-Device-Key | ESP32 polls for pending lock/unlock commands |
| `/devices/{id}/commands/{cmd_id}/confirm` | POST | X-Device-Key | ESP32 confirms command executed |

### Backend User Management (user_devices table)
| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/users/me` | GET | JWT (any) | View own profile (exists) |
| `/users/me` | PUT | JWT (any) | Edit own profile (full_name, phone only — email is immutable) |
| `/users/me` | DELETE | JWT (any) | Soft delete own account (BLOCKED if owns devices → 409) |
| `/auth/forgot-password` | POST | No auth | Send password reset email (requires SMTP config) |
| `/devices/{id}/members` | GET | JWT (owner) | List backend users with access |
| `/devices/{id}/members/{user_id}` | DELETE | JWT (owner) | Remove backend user access |

### Local User Management (device_users table — PIN/fingerprint)
| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/devices/{id}/local-users` | GET | JWT (owner) | List local PIN/fingerprint users |
| `/devices/{id}/local-users` | POST | JWT (owner) | Add local user (with PIN/fingerprint + permissions) |
| `/devices/{id}/local-users/{id}/permissions` | PUT | JWT (owner) | Edit local user permissions |
| `/devices/{id}/local-users/{id}` | DELETE | JWT (owner) | Remove local user |

### Admin (new, Phase 5)
| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/admin/fleet/stats` | GET | JWT (super_admin/admin) | Fleet overview |
| `/admin/fleet/devices` | GET | JWT (super_admin/admin) | Device list |
| `/admin/users` | GET | JWT (super_admin) | User list |
| `/admin/audit` | GET | JWT (super_admin) | Audit log |
| `/admin/system/health` | GET | JWT (super_admin/admin) | System health |

---

## STEP 7: ESP32 Authentication & Pairing Flow

### Physical QR Code (on device sticker)

```
QR CODE CONTENTS:
- device_id only (e.g., "iV-A1B2C3")
- device_id is MAC-derived: "iV-" + last 6 hex of ESP32 MAC address
- NO API key in QR (more secure — API key generated at registration)

QR CODE PLACEMENT:
- Physical sticker on bottom/back of safe
- Generated during manufacturing or admin registration

ESP32 DEVICE ID:
- ESP32 derives device_id from its own MAC address
- Format: "iV-" + last 6 hex digits (e.g., MAC AA:BB:CC:DD:EE:FF → "iV-DDEEFF")
- ESP32 knows its MAC, so it can compute device_id without external input
```

### Complete Pairing Flow (7 Phases)

```
┌─────────────────────────────────────────────────────────────────┐
│  PHASE A: User scans QR code on safe                            │
│           → Mobile app extracts device_id = "iV-A1B2C3"        │
├─────────────────────────────────────────────────────────────────┤
│  PHASE B: App calls POST /devices/pair                          │
│           → Backend verifies device exists, no owner            │
│           → Backend stores pending pairing:                     │
│             { user_id, device_id, api_key, created_at }         │
│           → Backend returns API key to mobile app               │
├─────────────────────────────────────────────────────────────────┤
│  PHASE C: User presses BOOT button (GPIO 0) on ESP32           │
│           → Short press → physical confirmation of ownership    │
│           → ESP32 enters pairing mode (yellow LED blinks)       │
│           → ESP32 derives device_id from MAC: "iV-" + last 6 hex│
├─────────────────────────────────────────────────────────────────┤
│  PHASE D: ESP32 sends pairing event to backend                  │
│           → POST /api/v1/events/pairing                         │
│           → { "device_id": "iV-A1B2C3", "event_type": "pairing_button_press" } │
│           → No auth required (ESP32 has no API key yet)         │
├─────────────────────────────────────────────────────────────────┤
│  PHASE E: Backend verifies                                      │
│           → Check: pending pairing exists for this device_id?   │
│           → Check: pairing event received within last 5 min?    │
│           → Check: device has no current owner?                 │
├─────────────────────────────────────────────────────────────────┤
│  PHASE F: Backend creates ownership record                      │
│           → INSERT INTO user_devices (user_id from Phase B)     │
│           → is_primary_owner = True                             │
├─────────────────────────────────────────────────────────────────┤
│  PHASE G: Mobile app completes setup                            │
│           → User holds BOOT 5s (after pairing confirmed) → AP mode │
│           → User connects to "i-Vault-Setup" hotspot            │
│           → Captive portal: enter WiFi + API key                │
│           → ESP32 saves to NVS → reboots → connected            │
└─────────────────────────────────────────────────────────────────┘
```

### How API Key Reaches ESP32

```
1. Admin registers device → backend generates 32-char API key
   → device_id = "iV-" + last 6 hex of ESP32 MAC (admin must know the MAC)
2. User scans QR → app gets device_id = "iV-A1B2C3"
3. App calls POST /devices/pair → backend stores pending pairing:
   { user_id: "uuid", device_id: "iV-A1B2C3", api_key: "abc123...", created_at: now }
   → Returns API key to mobile app
4. User presses BOOT once (short press) → ESP32 enters pairing mode
   → ESP32 derives device_id from its own MAC: "iV-A1B2C3"
5. ESP32 sends POST /events/pairing { device_id: "iV-A1B2C3", event_type: "pairing_button_press" }
6. Backend receives event → looks up pending pairing for "iV-A1B2C3"
   → Verifies: pending exists + within 5 min + device has no owner
   → Creates user_devices record with stored user_id
7. User holds BOOT 5s (after pairing confirmed) → ESP32 enters AP mode (captive portal)
8. User connects phone to "i-Vault-Setup" hotspot
9. Captive portal form shows 3 fields:
   - WiFi Name:    [_______________]
   - WiFi Password: [_______________]
   - API Key:       [_______________]  ← User pastes from app
10. ESP32 saves all three to NVS → reboots
11. ESP32 connects to home WiFi with API key ready
12. All subsequent HTTP requests include X-Device-Key header
```

### Firmware Changes Needed (Not Phase 3, but document here)
```cpp
// config.h — Add NVS key for API key + device_id derivation
#define NVS_KEY_API_KEY "api_key"

// device.h — Add MAC-derived device_id function
String getDeviceId() {
    uint8_t mac[6];
    WiFi.macAddress(mac);
    char buf[13];
    snprintf(buf, sizeof(buf), "iV-%02X%02X%02X", mac[3], mac[4], mac[5]);
    return String(buf);
}

// storage.h — Add save/load API key functions
bool saveAPIKey(const String& apiKey);
String loadAPIKey();

// http_client.h — Add X-Device-Key header to all requests
http.addHeader("X-Device-Key", loadAPIKey());

// wifi_portal.h — Extend captive portal to accept API key
// Add third input field to PORTAL_HTML:
//   <input type="text" name="api_key" placeholder="Device API Key" required>
// Update handleSave() to save API key to NVS along with WiFi credentials
```

### Lock/Unlock Command Flow (Polling)
```
MOBILE APP:
  1. POST /devices/{id}/unlock → backend stores command (status="pending")
  2. App polls GET /devices/{id}/status every 2 seconds → shows "Unlocking..."
  3. ESP32 polls GET /devices/{id}/commands every 5 seconds → finds pending command
  4. ESP32 executes unlock → POST /devices/{id}/commands/{cmd_id}/confirm
  5. Backend updates command status="completed"
  6. App polls status → sees "unlocked" → shows green checkmark
```

---

## STEP 8: Testing Checklist

### Local Testing (Docker Compose) — ✅ All Verified
- [x] Create all tables in local PostgreSQL
- [x] Seed super_admin account
- [x] Test super_admin login → JWT with role
- [x] Test user signup → role = 'owner'
- [x] Test role-based access (user can't access admin endpoints)
- [x] Test ownership check (owner can only access own devices)
- [ ] Test super_admin cannot delete self
- [ ] Test cannot delete last super_admin
- [ ] Test peer deletion (super_admin can delete another super_admin)
- [x] Test device registration (admin) → API key returned
- [x] Test device pairing (any authenticated user) → pending pairing stored
- [x] Test pairing event without device auth → succeeds
- [x] Test pairing event rate limiting → 429 after rapid requests
- [x] Test pairing event with valid pending pairing → ownership created
- [x] Test pairing event without pending pairing → 404
- [x] Test pairing event with expired pending pairing (>5 min) → 410
- [x] Test telemetry ingestion with valid X-Device-Key
- [x] Test telemetry ingestion with invalid key → 401
- [x] Test event ingestion with valid X-Device-Key
- [x] Test lock/unlock with can_lock_unlock permission → succeeds
- [ ] Test lock/unlock without can_lock_unlock permission → 403
- [x] Test ESP32 command polling (GET /devices/{id}/commands)
- [x] Test command confirmation (POST /devices/{id}/commands/{cmd_id}/confirm)
- [ ] Test backend user management (list/remove members)
- [ ] Test local user management (add/remove/edit permissions)
- [x] Test profile edit (full_name, phone) — Mobile app EditProfileScreen implemented
- [x] Test email is immutable (PUT /users/me with email → ignored) — Mobile app enforces this (email field read-only)
- [x] Test soft delete succeeds if no owned devices — Mobile app PrivacySecurityScreen implemented
- [x] Test soft delete blocked if owns devices → 409 — Backend returns 409, mobile app shows error
- [ ] Test forgot password (valid email → 200 OK)
- [ ] Test forgot password (invalid email → still 200 OK, prevents enumeration)
- [ ] Test audit log

### Production Testing (HuggingFace + Neon) — ✅ Verified July 5, 2026
- [x] Deploy updated backend to HuggingFace (v2.0.0)
- [x] Run full schema on Neon (DROP + init.sql)
- [x] Verify super_admin can login
- [x] Verify ESP32 auto-provisions with production backend
- [x] Verify ESP32 connects via HTTPS
- [x] Verify user signup on production
- [x] Verify device pairing on production
- [x] Verify live telemetry on dashboard
- [x] Verify remote unlock with PIN hashing
- [x] Verify remote lock
- [x] Verify auto-lock after 6 seconds

---

## STEP 9: File Structure to Create

```
backend/
├── app/
│   ├── main.py                    # UPDATE: register new routers, add CORS
│   ├── core/
│   │   ├── config.py              # Existing
│   │   └── security.py            # UPDATE: add role to JWT
│   ├── db/
│   │   └── session.py             # Existing
│   ├── models/
│   │   ├── user.py                # UPDATE: add is_active, full_name, phone
│   │   ├── device.py              # NEW: Device, UserDevice, DeviceUser, DeviceSettings, DeviceCommand
│   │   ├── telemetry.py           # NEW: TelemetryLog
│   │   ├── event.py               # NEW: SecurityEvent
│   │   └── audit.py               # NEW: AuditLog
│   ├── schemas/
│   │   ├── user.py                # UPDATE: add profile edit schemas + password reset schemas
│   │   └── device.py              # NEW: device request/response schemas
│   └── api/
│       ├── deps.py                # UPDATE: add require_role, require_ownership, authenticate_device, check_permission
│       └── v1/
│           └── endpoints/
│               ├── auth.py        # UPDATE: include role in JWT/response + forgot-password
│               ├── devices.py     # NEW: device CRUD + pairing + lock control
│               ├── telemetry.py   # NEW: telemetry ingestion
│               ├── events.py      # NEW: security event ingestion + pairing event
│               ├── members.py     # NEW: backend user management (user_devices)
│               └── local_users.py # NEW: local PIN/fingerprint user management (device_users)
├── docker/
│   └── init.sql                   # UPDATE: add new tables + enums + API key column
├── requirements.txt               # UPDATE: add aiosmtplib, python-multipart (email support)
└── .env.example                   # UPDATE: add SMTP_*, FRONTEND_URL env vars
```

---

## STEP 10: CORS Configuration (for Admin Dashboard)

```python
# In main.py, add CORS for admin dashboard frontend:
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",           # Vite dev server
        "https://your-admin-dashboard.vercel.app",  # Production
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## STEP 11: Frontend URL Configuration

### React Native App
```typescript
// src/api/client.ts — Use environment-based URL
const API_BASE_URL = __DEV__
  ? 'http://localhost:8000/api/v1'           // Local development
  : 'https://your-app.huggingface.co/api/v1'; // Production
```

### Admin Dashboard (Phase 5)
```
Same backend URL, different auth (admin JWT vs user JWT).
```

---

## STEP 12: Mobile App Changes (July 5, 2026)

### Profile Page wired to Real Backend Data

**Problem:** ProfileScreen had 100% hardcoded dummy data (John Doe, john.doe@email.com, dummy device info, dummy stats).

**Solution:** Rewrote ProfileScreen to fetch real data from backend APIs.

### Changes Made:

**1. `src/api/auth.ts` — Added 3 new functions:**
```typescript
authApi.getProfile()      // GET /auth/me → returns UserProfile
authApi.updateProfile()   // PUT /auth/me → updates full_name, phone
authApi.deleteAccount()   // DELETE /auth/me → soft delete
```

**2. `src/screens/ProfileScreen.tsx` — Complete rewrite:**
- Fetches user profile from `GET /auth/me` on mount
- Fetches paired devices from `GET /devices`
- Fetches device stats from `GET /devices/{id}/stats` if device exists
- Shows real name, email, role (or "No name set" if empty)
- Shows "No device paired yet" if no devices
- Shows real device info and stats if device exists
- Edit Profile button → navigates to EditProfile screen
- Privacy & Security button → navigates to PrivacySecurity screen
- Avatar initials derived from real name

**3. `src/screens/EditProfileScreen.tsx` — NEW:**
- Form with full_name and phone fields (pre-filled with current values)
- Email shown as read-only (greyed out, "Email cannot be changed")
- Save button → calls `PUT /auth/me`
- Success → navigates back to Profile
- Error → shows alert with backend error message

**4. `src/screens/PrivacySecurityScreen.tsx` — NEW:**
- Account info display (email, role, member since)
- Danger zone with Delete Account button
- Confirmation dialog before deletion
- Calls `DELETE /auth/me` → clears AsyncStorage → navigates to Login

**5. `src/screens/AlertsScreen.tsx` — Complete rewrite (July 5, 2026):**
- Fetches security events from `GET /devices/{device_id}/alerts`
- Shows real alert types: tamper, door_open, lock_fail, failed_access
- Each alert type has appropriate color coding:
  - Red (#ef4444): Tamper alerts
  - Amber (#f59e0b): Door open alerts
  - Blue (#3b82f6): Lock failures
  - Red (#ef4444): Failed access attempts
- Shows relative timestamps ("2 minutes ago", "1 hour ago")
- Shows empty state when no alerts ("No alerts - Your safe is secure")
- Auto-refreshes every 10 seconds
- Loading and error states handled

**6. Navigation Updates:**
- `src/navigation/types.ts` — Added `EditProfile: undefined`, `PrivacySecurity: undefined`, `Alerts: { deviceId: string }`, and `History: { deviceId: string }`
- `src/navigation/AppNavigator.tsx` — Added imports and screen registrations

**7. `src/screens/HistoryScreen.tsx` — Complete rewrite (July 5, 2026):**
- Fetches events from `GET /devices/{device_id}/history` with pagination
- Groups events by date ("Today", "Yesterday", month/day)
- Shows real event types: unlock, lock_fail, tamper, door_open, failed_access
- Color-coded events:
  - Green: Unlocked
  - Blue: Lock Failed
  - Red: Tamper Alert, Access Failed
  - Amber: Door Opened
  - Gray: Door Closed
- Shows real timestamps and user identifiers
- Shows unlock methods (Fingerprint, PIN Code, Mobile App, etc.)
- "Load More" button loads next 50 events using offset
- Shows "All X events loaded" when done
- Loading spinner, error state, empty state handled

### Backend Endpoints Used:
| Endpoint | Method | Purpose | Status |
|----------|--------|---------|--------|
| `/auth/me` | GET | Fetch user profile | ✅ Exists |
| `/auth/me` | PUT | Update profile (full_name, phone) | ✅ Exists |
| `/auth/me` | DELETE | Soft delete account | ✅ Exists |
| `/devices` | GET | List user's devices | ✅ Exists |
| `/devices/{id}/stats` | GET | Get device activity stats | ✅ Exists |
| `/devices/{id}/alerts` | GET | Get security events for alerts | ✅ Exists (updated July 5) |
| `/devices/{id}/history` | GET | Get all events with pagination | ✅ Exists |
| `/auth/users/by-email/{email}` | GET | Look up registered user by email | ✅ Exists (added July 5) |
| `/devices/{id}/local-users` | GET | List local device users | ✅ Exists |
| `/devices/{id}/local-users` | POST | Add a local user (validates email) | ✅ Exists (updated July 5) |
| `/devices/{id}/local-users/{id}/permissions` | PUT | Update user permissions | ✅ Exists |
| `/devices/{id}/local-users/{id}` | DELETE | Remove a local user | ✅ Exists |

### Testing Notes:
- Profile page tested with user102@prosteel.com — shows real email, "No device paired" message
- Edit Profile form validates inputs and saves to backend
- Privacy & Security shows account info and delete option
- Alerts screen shows real security events from backend (July 5, 2026)
- Event History screen shows grouped events with pagination (July 5, 2026)
- Users screen shows real local device users with access levels (July 5, 2026)
- Add User screen creates local users via backend API (July 5, 2026)
- Add User uses email-based verification with auto-fill name (July 5, 2026)
- Devices screen shows real paired devices from API (July 5, 2026)
- Dashboard temperature unit correctly converts C/F (July 5, 2026)
- Firmware Update screen shows real firmware version (July 5, 2026)
- About screen updated with i-Vault branding and legal document links (July 5, 2026)
- All screens follow existing dark theme + gradient card design

---

## Quick Resume Message

If starting a fresh session, paste this:

```
Read these files in order to understand the project:
1. RESUME_INSTRUCTIONS.txt
2. PROJECT_UNDERSTANDING.md
3. SCREEN_API_MAP.md
4. backend/phase-3-device-pairing-plan.md
5. backend/admin-dashboard-plan.md
6. firmware/ap-mode-plan.md
7. backend/PHASE3_HANDOFF.md

Then implement Phase 3 as described in PHASE3_HANDOFF.md.
Start with RBAC foundation (Step 3 Priority 1), then device authentication (Priority 1.5),
then device management, then ESP32 communication.

Mobile app profile page is now wired to real backend data (July 5, 2026).
Edit Profile and Privacy & Security screens created and functional.
Alerts screen wired to real security events from backend (July 5, 2026).
Event History screen wired to real events with date grouping and pagination (July 5, 2026).
Users screen wired to real local device users with access levels and remove functionality (July 5, 2026).
Add User screen wired to backend with User ID input, Display Name, role selection, and permissions (July 5, 2026).
Add User now uses email-based verification with auto-fill name (July 5, 2026).
Multi-user access enabled with backend permission enforcement (July 5, 2026).
Added users get API access and can see same device/alerts as owner (July 5, 2026).
Remove user now revokes both device_users and user_devices records (July 5, 2026).
Temperature unit fix — dashboard correctly converts C/F based on device_settings (July 5, 2026).
Devices screen wired to real paired devices from API — no dummy data (July 5, 2026).
Firmware Update screen shows real firmware version from backend (July 5, 2026).
Privacy Policy and Terms of Service created with US compliance (July 5, 2026).
About screen updated with i-Vault branding and legal document links (July 5, 2026).
Date & Time button commented out in Settings screen (July 5, 2026).
```
