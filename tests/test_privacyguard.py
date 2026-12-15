"""
tests/test_privacyguard.py
Automated unit & integration tests for PrivacyGuard.
Run with: pytest tests/test_privacyguard.py
"""

import io
import os
import tempfile
import unittest
import numpy as np
import cv2

from backend.app import create_app
from database.models import Scan, User, db
from network_scanning.network_analyzer import NetworkAnalyzer


class PrivacyGuardTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "UPLOAD_FOLDER": os.path.join(self.tmp_dir.name, "uploads"),
            "REPORTS_FOLDER": os.path.join(self.tmp_dir.name, "reports"),
            "WTF_CSRF_ENABLED": False,
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_dashboard_requires_login(self):
        res = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.headers["Location"])

    def test_register_login_and_user_isolation(self):
        # Register User A
        res = self.client.post("/register", data={
            "full_name": "Alice Tester",
            "email": "alice@example.com",
            "mobile_number": "9876543210",
            "password": "Password123!",
            "confirm_password": "Password123!",
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)

        # Verify password is hashed in DB
        with self.app.app_context():
            user = User.query.filter_by(email="alice@example.com").first()
            self.assertIsNotNone(user)
            self.assertNotEqual(user.password_hash, "Password123!")
            self.assertTrue(user.check_password("Password123!"))

            # Create User B with private scan
            user_b = User(full_name="Bob Private", email="bob@example.com", mobile_number="9999999999")
            user_b.set_password("SecretBob123!")
            db.session.add(user_b)
            db.session.flush()
            scan_b = Scan(
                user_id=user_b.id,
                scan_type="continuous",
                scanning_mode="offline",
                suspicious_count=0,
                inspection_summary="Bob test",
                final_safety_status="Your inspected area appears SAFE.",
            )
            db.session.add(scan_b)
            db.session.commit()
            scan_b_id = scan_b.id

        # Login as Alice
        self.client.post("/login", data={"email": "alice@example.com", "password": "Password123!"})
        dash = self.client.get("/dashboard")
        self.assertEqual(dash.status_code, 200)

        # Alice must NOT be able to access Bob's scan
        forbidden = self.client.get(f"/history/{scan_b_id}")
        self.assertEqual(forbidden.status_code, 404)

    def test_image_upload_inspection_and_pdf(self):
        self.client.post("/register", data={
            "full_name": "Scan User",
            "email": "scanner@example.com",
            "mobile_number": "9123456789",
            "password": "ScanPassword1!",
            "confirm_password": "ScanPassword1!",
        })
        self.client.post("/login", data={"email": "scanner@example.com", "password": "ScanPassword1!"})

        # Create synthetic test image with dark circle (lens-like) and bright spot
        img = np.full((240, 320, 3), 180, dtype=np.uint8)
        cv2.circle(img, (160, 120), 18, (15, 15, 15), -1)
        cv2.circle(img, (160, 120), 22, (240, 240, 240), 2)
        ok, buf = cv2.imencode(".jpg", img)
        self.assertTrue(ok)

        res = self.client.post("/api/scan/images", data={
            "images": (io.BytesIO(buf.tobytes()), "room_check.jpg"),
            "inspection_mode": "image_upload",
            "location_label": "Hotel Test Room",
        }, content_type="multipart/form-data")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertIn("scan_id", payload)
        self.assertIn(
            payload["final_safety_status"],
            [
                "Your inspected area appears SAFE.",
                "WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected.",
            ],
        )

        # Verify PDF report generation
        pdf_res = self.client.get(f"/reports/generate/{payload['scan_id']}")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.mimetype, "application/pdf")

    def test_network_oui_lookup(self):
        analyzer = NetworkAnalyzer()
        vendor, dev_type = analyzer._lookup_vendor("00:12:12:AA:BB:CC")
        self.assertEqual(vendor, "Hikvision")
        self.assertIn("Camera", dev_type)


if __name__ == "__main__":
    unittest.main()
