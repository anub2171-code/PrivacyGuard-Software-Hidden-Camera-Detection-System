-- ==============================================================================
-- PrivacyGuard MySQL Database Schema
-- Run in MySQL Workbench or CLI: mysql -u root -p < database/schema.sql
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS privacyguard_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE privacyguard_db;

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    mobile_number VARCHAR(25) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    preferred_language VARCHAR(10) NOT NULL DEFAULT 'en',
    reset_token VARCHAR(128) NULL,
    reset_token_expires DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_email (email)
) ENGINE=InnoDB;

-- 2. User Preferences Table
CREATE TABLE IF NOT EXISTS user_preferences (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    default_mode ENUM('online', 'offline', 'auto') NOT NULL DEFAULT 'auto',
    auto_flashlight TINYINT(1) NOT NULL DEFAULT 0,
    low_light_enhancement TINYINT(1) NOT NULL DEFAULT 1,
    sensitivity_level ENUM('standard', 'high') NOT NULL DEFAULT 'standard',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_pref_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. Scan History Table
CREATE TABLE IF NOT EXISTS scans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    scan_code VARCHAR(36) NOT NULL UNIQUE,
    user_id INT NOT NULL,
    scan_type VARCHAR(64) NOT NULL,         -- continuous, image_upload, ai_visual, lens_reflection, infrared, online_network, offline_scan
    scanning_mode ENUM('online', 'offline') NOT NULL DEFAULT 'offline',
    location_label VARCHAR(120) NULL,
    lighting_condition VARCHAR(40) NOT NULL DEFAULT 'normal',
    suspicious_count INT NOT NULL DEFAULT 0,
    max_confidence FLOAT NOT NULL DEFAULT 0.0,
    inspection_summary TEXT NOT NULL,
    final_safety_status VARCHAR(160) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_scan_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_scans_user_created (user_id, created_at DESC)
) ENGINE=InnoDB;

-- 4. Individual Scan Findings (Visual Detections & Image Results)
CREATE TABLE IF NOT EXISTS scan_findings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    scan_id INT NOT NULL,
    image_filename VARCHAR(255) NULL,
    annotated_filename VARCHAR(255) NULL,
    object_label VARCHAR(120) NOT NULL,
    detection_method VARCHAR(80) NOT NULL,  -- opencv_lens, reflection_spot, ir_emitter, pinhole_contour, ai_vision, network_oui
    confidence FLOAT NOT NULL DEFAULT 0.0,
    bbox_json TEXT NULL,                    -- JSON [x, y, w, h]
    details TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_finding_scan FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 5. Network Devices Discovered During Online Scans
CREATE TABLE IF NOT EXISTS network_devices (
    id INT AUTO_INCREMENT PRIMARY KEY,
    scan_id INT NOT NULL,
    device_name VARCHAR(160) NOT NULL,
    ip_address VARCHAR(45) NOT NULL,
    mac_address VARCHAR(32) NULL,
    manufacturer VARCHAR(120) NULL,
    device_type VARCHAR(80) NOT NULL,
    network_status VARCHAR(40) NOT NULL,
    is_suspicious TINYINT(1) NOT NULL DEFAULT 0,
    suspicion_reason TEXT NULL,
    open_ports VARCHAR(160) NULL,
    CONSTRAINT fk_netdev_scan FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 6. AI Chatbot History (Per User)
CREATE TABLE IF NOT EXISTS chat_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    role ENUM('user', 'assistant') NOT NULL,
    message TEXT NOT NULL,
    language VARCHAR(10) NOT NULL DEFAULT 'en',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_chat_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_chat_user_created (user_id, created_at ASC)
) ENGINE=InnoDB;

-- 7. PDF Reports Metadata Table
CREATE TABLE IF NOT EXISTS reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    report_code VARCHAR(40) NOT NULL UNIQUE,
    scan_id INT NOT NULL,
    user_id INT NOT NULL,
    file_path VARCHAR(255) NOT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_report_scan FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE,
    CONSTRAINT fk_report_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;
