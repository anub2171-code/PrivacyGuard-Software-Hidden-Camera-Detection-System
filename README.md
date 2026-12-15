# PrivacyGuard – Software-Based Hidden Camera Detection System

PrivacyGuard is a complete, software-based hidden camera detection assistance application built with **Python (Flask)**, **HTML5**, **CSS3**, **JavaScript**, **MySQL (SQLAlchemy)**, **OpenCV**, **ReportLab**, **Google Gemini AI**, and a **Flutter** cross-platform mobile companion for **Android, iOS, and macOS**.

---

## 1. Project Folder & File Structure

- `run.py` — Main Flask application runner (`python run.py`).
- `requirements.txt` — Python dependencies for backend, OpenCV, MySQL, ReportLab, and Gemini AI.
- `.env.example` — Environment template for Flask secret key, MySQL credentials, and Gemini API key.
- `config/settings.py` — Central configuration loader (database URI, session security, upload limits, supported languages).
- `database/schema.sql` — MySQL database schema (`users`, `user_preferences`, `scans`, `scan_findings`, `network_devices`, `chat_messages`, `reports`).
- `database/models.py` — SQLAlchemy ORM models with PBKDF2-SHA256 password hashing and strict `user_id` data isolation.
- `auth/routes.py` — Welcome page, Registration, Login, Forgot/Reset Password, Profile Update, Change Password, Account Deletion, and Logout.
- `backend/app.py` — Flask application factory, Flask-Login initialization, security headers, and multi-language context processor.
- `backend/dashboard_routes.py` — Dashboard overview, Scan History, Scan Details, Delete Scan, Private Upload serving, Settings, and Help.
- `backend/scanner_routes.py` — Live Continuous frame analysis, Multi-Image Upload/Capture inspection, Online Network scanning, and Offline Mode routes.
- `ai_models/camera_detector.py` — OpenCV computer-vision detector (Circular Hough Transform pinhole/lens detection, specular reflection detection, infrared LED pattern detection, optional YOLO object detection, optional Gemini Vision assist).
- `image_processing/enhancer.py` — Dark-room CLAHE enhancement, brightness/contrast adjustments, specular/IR masking, and bounding-box image annotation.
- `network_scanning/network_analyzer.py` — Real OS ARP cache inspection, subnet host probing, MAC OUI camera vendor matching (Hikvision, Dahua, Axis, Wyze, Reolink, ESP32-CAM, etc.), and RTSP/ONVIF port detection.
- `chatbot/gemini_assistant.py` & `chatbot/routes.py` — Real Gemini API conversational assistant with per-user persisted chat history and suggested questions.
- `pdf_reports/report_generator.py` & `pdf_reports/routes.py` — ReportLab PDF generator producing downloadable inspection reports.
- `localization/translations.py` — Multi-language support (`en`, `hi`, `mr`, `ta`, `te`, `es`, `fr`).
- `frontend/templates/` & `frontend/static/` — Responsive HTML5 templates, CSS3 stylesheet, and JavaScript modules (`connectivity.js`, `scanner.js`, `online_scan.js`, `chatbot.js`, `i18n.js`).
- `mobile_integration/flutter_app/` — Cross-platform Flutter app integrating native camera, hardware flashlight (`torch_light`), gallery picker, Wi-Fi subnet scanner, offline pixel inspection, and dashboard bridge for Android, iOS, and macOS.
- `tests/test_privacyguard.py` — Automated unit and integration tests.

---

## 2. Running the Project in Visual Studio Code

1. Open the extracted `PrivacyGuard` folder in **VS Code**.
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS / Linux:
   source .venv/bin/activate
   ```
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and fill in your values:
   ```bash
   cp .env.example .env
   ```

---

## 3. Database Configuration (MySQL)

1. Start your MySQL server (MySQL 8.0+ / MariaDB).
2. Create the database and tables:
   ```bash
   mysql -u root -p < database/schema.sql
   ```
3. Create a dedicated MySQL user or update `.env` with `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_HOST`, `MYSQL_PORT`, and `MYSQL_DATABASE`.
4. *(Optional for quick local testing without MySQL)*: Set `DATABASE_URL=sqlite:///privacyguard.db` in `.env`.

---

## 4. Configuring AI API Keys & Optional YOLO Model

1. Add your Google Gemini API key to `.env`:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   GEMINI_MODEL=gemini-2.5-flash
   ```
2. *(Optional)* For local YOLO object detection, uncomment `ultralytics` in `requirements.txt`, install it, and place `yolov8n.pt` at `ai_models/weights/yolov8n.pt`.

---

## 5. Running & Testing the Application

1. Start the Flask server:
   ```bash
   python run.py
   ```
2. Open `http://127.0.0.1:5000` in your browser (note: camera access on mobile LAN IPs requires HTTPS—see Section 7).
3. Run the automated test suite:
   ```bash
   pytest tests/test_privacyguard.py
   ```

### Feature Testing Checklist
- **Registration & Login:** Register a new account at `/register`, verify `/dashboard` redirects to `/login` when logged out, test Forgot/Reset Password.
- **Scanner & Dark Room:** Open **Click to Scan**, allow camera permission, test Continuous Scanning (Start / Pause / Resume / Stop), Flashlight toggle, Brightness/Contrast sliders, Lens Reflection, and Infrared Inspection.
- **Multi-Image Inspection:** Upload multiple room photos or capture photos directly from the camera and review per-image findings and bounding boxes.
- **Online & Offline Switching:** Disconnect Wi-Fi/internet to verify the header switches smoothly to **Offline Mode** without crashing; reconnect to restore **Online Mode** and run **Online Scanning** to view local IP/MAC/port inspection.
- **AI Chatbot & PDF Reports:** Ask privacy questions in **AI Chatbot**, then open **Scan History** or **PDF Reports** to download a ReportLab PDF.

---

## 6. Building & Running the Mobile App (Android, iOS, macOS)

1. Install **Flutter SDK** (`>= 3.4.0`), Android Studio (for Android), and Xcode (on macOS for iOS/macOS).
2. Navigate to the Flutter folder:
   ```bash
   cd mobile_integration/flutter_app
   flutter pub get
   ```
3. **Android:**
   ```bash
   flutter run -d android
   flutter build apk --release
   ```
4. **iOS (requires macOS + Xcode):**
   ```bash
   flutter run -d ios
   flutter build ios --release
   ```
5. **macOS Desktop:**
   ```bash
   flutter config --enable-macos-desktop
   flutter run -d macos
   ```
6. Update `backendUrl` in `lib/main.dart` to point to your deployed HTTPS Flask server URL when testing outside the Android emulator (`10.0.2.2:5000`).

---

## 7. Production Deployment

1. Set `FLASK_ENV=production` and `SESSION_COOKIE_SECURE=True` in `.env`.
2. Run behind Gunicorn + Nginx with TLS/HTTPS (required by Android/iOS browsers for `getUserMedia` camera & flashlight access):
   ```bash
   pip install gunicorn
   gunicorn -w 4 -b 127.0.0.1:8000 run:app
   ```
3. Configure Nginx as an HTTPS reverse proxy forwarding to `127.0.0.1:8000` with `client_max_body_size 32M`.
