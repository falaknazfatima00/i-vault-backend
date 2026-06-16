-- Initialize i-Vault Database for PostgreSQL

-- Create ENUM types
DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('owner', 'user');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE device_status AS ENUM ('active', 'offline', 'maintenance');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE event_type AS ENUM ('unlock', 'tamper', 'lock_fail');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE unlock_method AS ENUM ('fingerprint', 'pin', 'key', 'app');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- Create Users table
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role user_role DEFAULT 'user',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create Devices table
CREATE TABLE IF NOT EXISTS devices (
    device_id VARCHAR(50) PRIMARY KEY,
    qr_code VARCHAR(100),
    firmware_version VARCHAR(20),
    last_online TIMESTAMP WITH TIME ZONE,
    status device_status DEFAULT 'active'
);

-- Create User-Device linking table
CREATE TABLE IF NOT EXISTS user_devices (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    device_id VARCHAR(50) REFERENCES devices(device_id) ON DELETE CASCADE,
    is_primary_owner BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (user_id, device_id)
);

-- Create Telemetry Logs (Optimized for future TimeScaleDB)
CREATE TABLE IF NOT EXISTS telemetry_logs (
    id BIGSERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id),
    temp DECIMAL(5,2),
    humidity DECIMAL(5,2),
    battery_level INT,
    door_status BOOLEAN,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create Security Events
CREATE TABLE IF NOT EXISTS security_events (
    id BIGSERIAL PRIMARY KEY,
    device_id VARCHAR(50) REFERENCES devices(device_id),
    event_type event_type NOT NULL,
    method unlock_method,
    user_identifier VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_telemetry_device_time ON telemetry_logs(device_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_security_device_time ON security_events(device_id, created_at DESC);
