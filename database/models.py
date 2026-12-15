"""
database/models.py
SQLAlchemy ORM models for PrivacyGuard.
All user-owned records (scans, findings, network devices, chat history, reports)
are strictly linked via user_id foreign keys so one user can never access another user's data.
"""

from datetime import datetime, timezone
import uuid
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    mobile_number = db.Column(db.String(25), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    preferred_language = db.Column(db.String(10), nullable=False, default="en")
    reset_token = db.Column(db.String(128), nullable=True)
    reset_token_expires = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    # Relationships
    preferences = db.relationship(
        "UserPreference", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    scans = db.relationship(
        "Scan", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    chat_messages = db.relationship(
        "ChatMessage", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )
    reports = db.relationship(
        "Report", backref="user", lazy="dynamic", cascade="all, delete-orphan"
    )

    def set_password(self, raw_password: str) -> None:
        """Hash password securely using PBKDF2-SHA256 via Werkzeug."""
        self.password_hash = generate_password_hash(
            raw_password, method="pbkdf2:sha256", salt_length=16
        )

    def check_password(self, raw_password: str) -> bool:
        """Verify plaintext password against stored hash."""
        return check_password_hash(self.password_hash, raw_password)


class UserPreference(db.Model):
    __tablename__ = "user_preferences"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    default_mode = db.Column(db.String(16), nullable=False, default="auto")
    auto_flashlight = db.Column(db.Boolean, nullable=False, default=False)
    low_light_enhancement = db.Column(db.Boolean, nullable=False, default=True)
    sensitivity_level = db.Column(db.String(16), nullable=False, default="standard")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Scan(db.Model):
    __tablename__ = "scans"

    id = db.Column(db.Integer, primary_key=True)
    scan_code = db.Column(
        db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4())[:12].upper()
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scan_type = db.Column(db.String(64), nullable=False)
    scanning_mode = db.Column(db.String(16), nullable=False, default="offline")
    location_label = db.Column(db.String(120), nullable=True)
    lighting_condition = db.Column(db.String(40), nullable=False, default="normal")
    suspicious_count = db.Column(db.Integer, nullable=False, default=0)
    max_confidence = db.Column(db.Float, nullable=False, default=0.0)
    inspection_summary = db.Column(db.Text, nullable=False)
    final_safety_status = db.Column(db.String(160), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    findings = db.relationship(
        "ScanFinding", backref="scan", lazy="joined", cascade="all, delete-orphan"
    )
    network_devices = db.relationship(
        "NetworkDevice", backref="scan", lazy="joined", cascade="all, delete-orphan"
    )
    reports = db.relationship(
        "Report", backref="scan", lazy="dynamic", cascade="all, delete-orphan"
    )


class ScanFinding(db.Model):
    __tablename__ = "scan_findings"

    id = db.Column(db.Integer, primary_key=True)
    scan_id = db.Column(
        db.Integer, db.ForeignKey("scans.id", ondelete="CASCADE"), nullable=False
    )
    image_filename = db.Column(db.String(255), nullable=True)
    annotated_filename = db.Column(db.String(255), nullable=True)
    object_label = db.Column(db.String(120), nullable=False)
    detection_method = db.Column(db.String(80), nullable=False)
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    bbox_json = db.Column(db.Text, nullable=True)
    details = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class NetworkDevice(db.Model):
    __tablename__ = "network_devices"

    id = db.Column(db.Integer, primary_key=True)
    scan_id = db.Column(
        db.Integer, db.ForeignKey("scans.id", ondelete="CASCADE"), nullable=False
    )
    device_name = db.Column(db.String(160), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    mac_address = db.Column(db.String(32), nullable=True)
    manufacturer = db.Column(db.String(120), nullable=True)
    device_type = db.Column(db.String(80), nullable=False)
    network_status = db.Column(db.String(40), nullable=False)
    is_suspicious = db.Column(db.Boolean, nullable=False, default=False)
    suspicion_reason = db.Column(db.Text, nullable=True)
    open_ports = db.Column(db.String(160), nullable=True)


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = db.Column(db.String(16), nullable=False)
    message = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(10), nullable=False, default="en")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    report_code = db.Column(db.String(40), unique=True, nullable=False)
    scan_id = db.Column(
        db.Integer, db.ForeignKey("scans.id", ondelete="CASCADE"), nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    file_path = db.Column(db.String(255), nullable=False)
    generated_at = db.Column(db.DateTime, nullable=False, default=utcnow)
