# Phase 5: Admin Dashboard — Implementation Plan

> **Date:** June 28, 2026
> **Status:** Planned (After Phase 3)
> **Frontend:** React + Vite (Web)
> **Backend:** FastAPI (existing backend with admin endpoints)

---

## 1. Objective

Build a manufacturer-facing web dashboard for monitoring fleet health, device status, and system metrics. The dashboard provides read-only access to aggregated data — no user-specific data or unlock history is visible (Zero Visibility policy).

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    ADMIN DASHBOARD ARCHITECTURE                  │
│                                                                 │
│  ┌──────────────┐     REST API      ┌──────────────┐           │
│  │  React + Vite │ ───────────────→ │   FastAPI    │           │
│  │  (Web App)    │                  │  Admin API   │           │
│  └──────────────┘                  │  Endpoints   │           │
│                                    └──────┬───────┘           │
│                                           │                    │
│                                           ↓                    │
│                                    ┌──────────────┐           │
│                                    │  PostgreSQL  │           │
│                                    │  (Neon)      │           │
│                                    └──────────────┘           │
└─────────────────────────────────────────────────────────────────┘
```

### Deployment
- **Frontend:** Vercel (free tier) or same HuggingFace Space
- **Backend:** Existing FastAPI on HuggingFace Spaces
- **Database:** Existing Neon PostgreSQL

---

## 3. RBAC (Role-Based Access Control)

### 3.1 Role Hierarchy

| Role | Description | Can Do |
|------|-------------|--------|
| `super_admin` | System owner, full control | Everything. Cannot delete self. Cannot delete last super_admin. |
| `admin` | Manufacturer staff | Read-only fleet access. Can manage devices. |
| `owner` | Safe owner | Full control over own devices only. |
| `user` | Family/Staff | Limited to assigned device. |

### 3.2 Permission Matrix

| Action | super_admin | admin | owner | user |
|--------|:-----------:|:-----:|:-----:|:----:|
| **System** |
| View fleet dashboard | ✅ | ✅ | ❌ | ❌ |
| Modify system settings | ✅ | ❌ | ❌ | ❌ |
| View audit logs | ✅ | ❌ | ❌ | ❌ |
| **Users** |
| Create admin account | ✅ | ❌ | ❌ | ❌ |
| Delete any user | ✅ | ❌ | ❌ | ❌ |
| Delete other super_admin | ✅ (peer) | ❌ | ❌ | ❌ |
| Delete own account | ❌ (soft only) | ✅ | ✅ | ✅ |
| Edit own profile | ✅ | ✅ | ✅ | ✅ |
| **Devices** |
| Register device | ✅ | ✅ | ❌ | ❌ |
| Pair device | ❌ | ❌ | ✅ | ❌ |
| View own device | ❌ | ❌ | ✅ | ✅ |
| View fleet devices | ✅ | ✅ | ❌ | ❌ |
| Transfer ownership | ✅ | ❌ | ❌ | ❌ |
| **Device Users** |
| Add user to device | ❌ | ❌ | ✅ | ❌ |
| Edit user permissions | ❌ | ❌ | ✅ | ❌ |
| Remove user from device | ❌ | ❌ | ✅ | ❌ |
| **Lock Control** |
| Lock/Unlock own device | ❌ | ❌ | ✅ | ✅ |
| Remote lock/unlock (any) | ✅ | ❌ | ❌ | ❌ |

### 3.3 Protected Resources Rules

```python
PROTECTED_RULES = {
    # Super Admin Protection
    "super_admin_self_deletion": "blocked",        # Can't delete yourself
    "super_admin_last_admin_protection": True,      # Can't delete last super_admin
    "super_admin_peer_deletion": True,              # Other super_admins can delete you
    "super_admin_password_confirm": True,           # Must re-enter password for dangerous ops
    "super_admin_role_not_changeable": True,        # Can't demote super_admin

    # Soft Delete
    "soft_delete_enabled": True,                    # Deactivate before hard delete
    "soft_delete_grace_period_days": 30,            # 30-day grace period
    "soft_delete_reactivation": True,               # Can be reactivated

    # Audit
    "audit_all_deletions": True,                    # Log every delete operation
    "audit_all_role_changes": True,                 # Log every role change
    "audit_all_device_operations": True,            # Log device register/pair/transfer
}
```

---

## 4. Database Schema Changes

### 4.1 Extend Users Table

```sql
-- Add new columns to users table
ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT TRUE;
ALTER TABLE users ADD COLUMN full_name VARCHAR(255);
ALTER TABLE users ADD COLUMN phone VARCHAR(20);
ALTER TABLE users ADD COLUMN deactivated_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE users ADD COLUMN last_login_at TIMESTAMP WITH TIME ZONE;

-- Extend role enum
ALTER TYPE user_role ADD VALUE 'super_admin';
ALTER TYPE user_role ADD VALUE 'admin';
```

### 4.2 Audit Log Table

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

CREATE INDEX idx_audit_user ON audit_log(user_id, created_at DESC);
CREATE INDEX idx_audit_action ON audit_log(action, created_at DESC);
CREATE INDEX idx_audit_target ON audit_log(target_type, target_id);
```

### 4.3 Device Settings Table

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

### 4.4 Device Users Table (enrolled users on a safe)

```sql
CREATE TABLE IF NOT EXISTS device_users (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    user_identifier VARCHAR(50) NOT NULL,   -- PIN or fingerprint ID
    role VARCHAR(20) DEFAULT 'user',        -- 'owner', 'family', 'guest'
    display_name VARCHAR(100),
    permissions JSONB DEFAULT '{"lock_unlock": true, "view_history": true, "manage_settings": false}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(device_id, user_identifier)
);
```

---

## 5. Backend API Endpoints (Admin)

### 5.1 Admin Authentication

```
POST /api/v1/admin/login
Body: { "email": "admin@prosteel.com", "password": "..." }
Response: { "access_token": "...", "role": "super_admin" }

GET /api/v1/admin/me
Response: { "id": "...", "email": "...", "role": "super_admin", "last_login": "..." }
```

### 5.2 Fleet Dashboard

```
GET /api/v1/admin/fleet/stats
Response: {
    "total_devices": 1500,
    "online_devices": 1200,
    "offline_devices": 300,
    "total_users": 4500,
    "firmware_versions": {
        "2.0.0": 800,
        "2.3.1": 700
    }
}

GET /api/v1/admin/fleet/devices?status=online&page=1&limit=50
Response: {
    "devices": [...],
    "total": 1200,
    "page": 1,
    "limit": 50
}

GET /api/v1/admin/fleet/devices/{device_id}
Response: {
    "device_id": "SAFE-001",
    "status": "active",
    "last_online": "2026-06-28T10:30:00Z",
    "firmware_version": "2.3.1",
    "owner_email": "user@email.com",
    "registered_at": "2026-01-15T08:00:00Z"
}
```

### 5.3 User Management (Admin)

```
GET /api/v1/admin/users?page=1&limit=50
Response: {
    "users": [...],
    "total": 4500,
    "page": 1,
    "limit": 50
}

POST /api/v1/admin/users
Body: { "email": "...", "password": "...", "role": "admin", "full_name": "..." }
Response: { "id": "...", "email": "...", "role": "admin" }

DELETE /api/v1/admin/users/{user_id}
Body: { "confirm_password": "..." }    -- Required for safety
Response: { "status": "deactivated", "reactivation_deadline": "..." }

PUT /api/v1/admin/users/{user_id}/role
Body: { "role": "admin", "confirm_password": "..." }
Response: { "id": "...", "role": "admin" }
```

### 5.4 Device Management (Admin)

```
POST /api/v1/admin/devices/register
Body: { "device_id": "SAFE-001", "device_name": "My Safe", "qr_code": "..." }
Response: { "device_id": "SAFE-001", "status": "active" }

DELETE /api/v1/admin/devices/{device_id}
Body: { "confirm_password": "..." }
Response: { "status": "removed" }

PUT /api/v1/admin/devices/{device_id}/firmware
Body: { "firmware_version": "2.4.0" }
Response: { "device_id": "SAFE-001", "firmware_version": "2.4.0" }
```

### 5.5 Audit Log (Admin Only)

```
GET /api/v1/admin/audit?page=1&limit=100&action=user_delete
Response: {
    "logs": [
        {
            "id": 1,
            "user_id": "...",
            "action": "user_delete",
            "target_type": "user",
            "target_id": "...",
            "ip_address": "...",
            "created_at": "..."
        }
    ],
    "total": 50,
    "page": 1,
    "limit": 100
}
```

### 5.6 System Health

```
GET /api/v1/admin/system/health
Response: {
    "api_status": "healthy",
    "database_status": "connected",
    "uptime_seconds": 864000,
    "api_latency_ms": 45,
    "active_connections": 120,
    "last_deployment": "2026-06-28T08:00:00Z"
}
```

---

## 6. Frontend (React + Vite)

### 6.1 Tech Stack

| Library | Purpose |
|---------|---------|
| React 18 | UI framework |
| Vite | Build tool |
| React Router | Navigation |
| Axios | HTTP client |
| Recharts | Charts (device stats, firmware distribution) |
| Tailwind CSS | Styling |
| Lucide React | Icons |

### 6.2 Pages

| Page | Purpose |
|------|---------|
| **Login** | Admin authentication |
| **Dashboard** | Fleet overview with key metrics |
| **Devices** | Searchable/filterable device list |
| **Device Detail** | Individual device info, owner, status |
| **Users** | User list, manage roles |
| **Firmware** | Version distribution, update tracking |
| **Audit Log** | System activity history |
| **Settings** | System configuration (super_admin only) |

### 6.3 Dashboard Layout

```
┌─────────────────────────────────────────────────────────────────┐
│  ADMIN DASHBOARD                              [Admin Name] [v] │
├─────────────┬───────────────────────────────────────────────────┤
│  Dashboard  │                                                   │
│  Devices    │   Fleet Overview                                  │
│  Users      │   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌───────┐ │
│  Firmware   │   │ Total   │ │ Online  │ │ Offline │ │ Users │ │
│  Audit Log  │   │ 1,500   │ │ 1,200   │ │ 300     │ │ 4,500 │ │
│  Settings   │   └─────────┘ └─────────┘ └─────────┘ └───────┘ │
│             │                                                   │
│             │   Device Status        Firmware Distribution      │
│             │   ┌──────────────┐    ┌──────────────────────┐   │
│             │   │  [Pie Chart] │    │  [Bar Chart]         │   │
│             │   │  Online/Off  │    │  v2.0.0 vs v2.3.1    │   │
│             │   └──────────────┘    └──────────────────────┘   │
│             │                                                   │
│             │   Recent Activity                                │
│             │   ┌──────────────────────────────────────────┐   │
│             │   │  [Table] Last 10 events                   │   │
│             │   └──────────────────────────────────────────┘   │
└─────────────┴───────────────────────────────────────────────────┘
```

---

## 7. Security Rules

| Rule | Description |
|------|-------------|
| Admin JWT Required | All admin endpoints require valid admin JWT |
| Role Check | Middleware verifies `role in ['super_admin', 'admin']` |
| Password Confirmation | Destructive actions require password re-entry |
| Super Admin Protection | Can't delete self, can't delete last super_admin |
| Audit Logging | All admin actions logged to `audit_log` table |
| Rate Limiting | Admin endpoints rate-limited to prevent abuse |
| CORS Restriction | Dashboard frontend domain only |

---

## 8. Implementation Phases

| Phase | What | When |
|-------|------|------|
| **Phase 3** | RBAC foundation: roles, permissions, middleware, audit log table, soft delete | NOW |
| **Phase 5a** | Admin API endpoints (fleet stats, user management, device management) | After Phase 3 |
| **Phase 5b** | React + Vite frontend (dashboard, devices, users, audit pages) | After Phase 5a |
| **Phase 5c** | Deployment (Vercel for frontend, existing HuggingFace for backend) | After Phase 5b |

---

## 9. Zero Visibility Policy

The Admin Dashboard MUST NOT expose:

| Forbidden Data | Reason |
|----------------|--------|
| User PINs | Privacy |
| Fingerprint templates | Privacy |
| Unlock history (who unlocked when) | Privacy |
| Personal user data (emails shown as hashes) | Privacy |
| Safe contents | Privacy |

The Admin Dashboard CAN expose:

| Allowed Data | Reason |
|--------------|--------|
| Device count, status, firmware version | Fleet health |
| Online/offline connectivity | Maintenance |
| Telemetry aggregates (avg temp, battery) | System health |
| Admin login history | Security audit |
| Device registration dates | Business metrics |

---

## 10. Notes

- **RBAC foundation is built in Phase 3** — admin endpoints just layer on top
- **Super admin seed account** created in `init.sql` or migration script
- **Same backend** serves both mobile app and admin dashboard
- **Frontend is separate project** — can be built independently after backend admin endpoints exist
- **Future enhancements:** Real-time WebSocket updates, email alerts for offline devices, automated firmware OTA updates
