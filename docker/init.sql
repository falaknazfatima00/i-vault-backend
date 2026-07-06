-- ============================================================
-- i-Vault Database Schema — PostgreSQL (Docker + Neon)
-- ============================================================

-- ============================================================
-- 1. ENUM TYPES
-- ============================================================

DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('owner', 'user');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- Extend user_role with admin roles (must be separate transaction)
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

DO $$ BEGIN
    CREATE TYPE device_status AS ENUM ('active', 'offline', 'maintenance');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE event_type AS ENUM ('unlock', 'tamper', 'lock_fail', 'pairing_button_press', 'door_open', 'door_close', 'tamper_alert', 'door_opened', 'door_closed', 'failed_access', 'owner_transfer');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    ALTER TYPE event_type ADD VALUE 'setup_step';
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    ALTER TYPE event_type ADD VALUE 'setup_complete';
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    ALTER TYPE event_type ADD VALUE 'enrollment_complete';
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE unlock_method AS ENUM ('fingerprint', 'pin', 'key', 'app', 'app_command', 'pin_entry', 'biometrics', 'pairing_mode', 'reed_switch', 'vibration_sensor');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    ALTER TYPE unlock_method ADD VALUE 'backup_pin';
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- ============================================================
-- 2. USERS TABLE (extended)
-- ============================================================

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role user_role DEFAULT 'user',
    is_active BOOLEAN DEFAULT TRUE,
    full_name VARCHAR(255),
    phone VARCHAR(20),
    deactivated_at TIMESTAMP WITH TIME ZONE,
    last_login_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 3. DEVICES TABLE (extended with api_key)
-- ============================================================

CREATE TABLE IF NOT EXISTS devices (
    device_id VARCHAR(50) PRIMARY KEY,
    device_name VARCHAR(100),
    qr_code VARCHAR(100),
    api_key VARCHAR(100),
    firmware_version VARCHAR(20),
    last_online TIMESTAMP WITH TIME ZONE,
    status device_status DEFAULT 'active',
    wifi_ssid VARCHAR(100),
    wifi_rssi INTEGER,
    wifi_ip VARCHAR(45),
    setup_complete BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 4. USER_DEVICES — backend user <-> device ownership
-- ============================================================

CREATE TABLE IF NOT EXISTS user_devices (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    is_primary_owner BOOLEAN DEFAULT FALSE,
    paired_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, device_id)
);

-- ============================================================
-- 5. DEVICE_USERS — local PIN/fingerprint users (on-device)
-- ============================================================

CREATE TABLE IF NOT EXISTS device_users (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    user_identifier VARCHAR(50) NOT NULL,
    display_name VARCHAR(100),
    access_level VARCHAR(20) DEFAULT 'guest',
    permissions JSONB DEFAULT '{"can_lock_unlock": true, "can_view_history": true, "can_view_alerts": true, "can_manage_settings": false}',
    is_active BOOLEAN DEFAULT TRUE,
    fingerprint_template_id INTEGER,
    has_fingerprint BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(device_id, user_identifier)
);

-- ============================================================
-- 6. DEVICE_SETTINGS — per-device configuration
-- ============================================================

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
    display_preset VARCHAR(20) DEFAULT 'display_all',
    temp_unit VARCHAR(1) DEFAULT 'C',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(device_id)
);

-- ============================================================
-- 7. DEVICE_COMMANDS — lock/unlock polling
-- ============================================================

CREATE TABLE IF NOT EXISTS device_commands (
    id SERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    command VARCHAR(20) NOT NULL,
    pin_hash VARCHAR(64),
    params JSONB,
    status VARCHAR(20) DEFAULT 'pending',
    issued_by UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    executed_at TIMESTAMP WITH TIME ZONE
);

-- ============================================================
-- 8. TELEMETRY_LOGS — sensor data from ESP32
-- ============================================================

CREATE TABLE IF NOT EXISTS telemetry_logs (
    id BIGSERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    temp DECIMAL(5,2),
    humidity DECIMAL(5,2),
    battery_level INT,
    door_status BOOLEAN,
    lock_state VARCHAR(20),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 9. SECURITY_EVENTS — access/tamper/door events
-- ============================================================

CREATE TABLE IF NOT EXISTS security_events (
    id BIGSERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    event_type event_type NOT NULL,
    method unlock_method,
    user_identifier VARCHAR(50),
    details JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 10. AUDIT_LOG — admin/system action history
-- ============================================================

CREATE TABLE IF NOT EXISTS audit_log (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(50) NOT NULL,
    target_type VARCHAR(50),
    target_id VARCHAR(100),
    details JSONB,
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 11. INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_telemetry_device_time ON telemetry_logs(device_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_security_device_time ON security_events(device_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_log(target_type, target_id);
CREATE INDEX IF NOT EXISTS idx_commands_device_status ON device_commands(device_id, status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_devices_user ON user_devices(user_id);
CREATE INDEX IF NOT EXISTS idx_user_devices_device ON user_devices(device_id);
CREATE INDEX IF NOT EXISTS idx_device_users_device ON device_users(device_id);

-- ============================================================
-- 12. SEED DATA — super_admin account
-- ============================================================

-- Password: admin123 (bcrypt hash)
-- Generate your own: python -c "from passlib.context import CryptContext; print(CryptContext(schemes=['bcrypt']).hash('admin123'))"
INSERT INTO users (id, email, password_hash, role, is_active, full_name)
VALUES (
    '00000000-0000-0000-0000-000000000001'::uuid,
    'admin@prosteel.com',
    '$2b$12$Y8EEpaS9tNDWgsSCS8GZHeu3kNlZ5zJ6gsc9JQ2VnaWAwpFosh7mW',
    'super_admin',
    TRUE,
    'System Admin'
)
ON CONFLICT (id) DO NOTHING;
