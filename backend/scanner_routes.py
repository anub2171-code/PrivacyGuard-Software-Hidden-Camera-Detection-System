"""
backend/scanner_routes.py
Scanner views and API endpoints for:
- Continuous Scanning (live frame analysis)
- Image Upload & Camera Capture Inspection (multi-photo analysis)
- AI-Assisted Visual Inspection
- Lens Reflection Assistance
- Infrared Inspection
- Dark-Room / Low-Light Enhancement
- Online Network Inspection & Offline Mode
"""

import os
import json
import uuid
from flask import (
    Blueprint,
    current_app,
    jsonify,
    render_template,
    request,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ai_models.camera_detector import CameraDetector
from database.models import NetworkDevice, Scan, ScanFinding, db
from network_scanning.network_analyzer import NetworkAnalyzer

scanner_bp = Blueprint("scanner", __name__)

SAFE_STATUS = "Your inspected area appears SAFE."
UNSAFE_STATUS = "WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected."


def _allowed_image(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]


def _build_safety_declaration(suspicious_count: int) -> str:
    return UNSAFE_STATUS if suspicious_count > 0 else SAFE_STATUS


@scanner_bp.route("/scanner")
@login_required
def scanner_hub():
    """Main dedicated hidden-camera scanner interface."""
    mode = request.args.get("mode", "continuous")
    return render_template("scanner.html", initial_mode=mode)


@scanner_bp.route("/online-scan")
@login_required
def online_scan_page():
    """Dedicated Online Scanning Mode view."""
    return render_template("online_scan.html")


@scanner_bp.route("/offline-scan")
@login_required
def offline_scan_page():
    """Dedicated Offline Scanning Mode view."""
    return render_template("offline_scan.html")


@scanner_bp.route("/api/connectivity-check", methods=["GET"])
@login_required
def connectivity_check():
    """Lightweight endpoint used by frontend to verify server & online status."""
    return jsonify({"status": "connected", "online": True})


@scanner_bp.route("/api/scan/frame", methods=["POST"])
@login_required
def analyze_live_frame():
    """
    Analyze a single live video frame (base64 JPEG/PNG) for Continuous Scanning,
    Lens Reflection Assistance, Infrared Inspection, or Dark-Room Inspection.
    """
    payload = request.get_json(silent=True) or {}
    frame_b64 = payload.get("frame", "")
    inspection_mode = payload.get("inspection_mode", "continuous")
    lighting_condition = payload.get("lighting_condition", "normal")
    brightness = float(payload.get("brightness", 1.0))
    contrast = float(payload.get("contrast", 1.0))
    use_ai = bool(payload.get("use_ai", False)) and payload.get("connectivity") == "online"

    if not frame_b64:
        return jsonify({"error": "No camera frame provided."}), 400

    sensitivity = (
        current_user.preferences.sensitivity_level
        if current_user.preferences
        else "standard"
    )
    detector = CameraDetector(
        gemini_api_key=current_app.config.get("GEMINI_API_KEY", ""),
        gemini_model=current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash"),
        yolo_model_path=current_app.config.get("YOLO_MODEL_PATH", ""),
    )

    result = detector.analyze_base64_frame(
        frame_b64=frame_b64,
        inspection_mode=inspection_mode,
        lighting_condition=lighting_condition,
        brightness=brightness,
        contrast=contrast,
        sensitivity=sensitivity,
        use_gemini_vision=use_ai,
    )
    return jsonify(result)


@scanner_bp.route("/api/scan/save-continuous", methods=["POST"])
@login_required
def save_continuous_scan():
    """Persist a completed continuous / lens / IR / offline scan session to MySQL."""
    payload = request.get_json(silent=True) or {}
    scan_type = payload.get("scan_type", "continuous")
    scanning_mode = payload.get("scanning_mode", "offline")
    location_label = (payload.get("location_label") or "").strip()[:120]
    lighting_condition = payload.get("lighting_condition", "normal")
    detections = payload.get("detections", [])

    suspicious_count = len(detections)
    max_conf = max((float(d.get("confidence", 0)) for d in detections), default=0.0)
    final_status = _build_safety_declaration(suspicious_count)

    summary = (
        f"Completed {scan_type} inspection in {scanning_mode} mode "
        f"({lighting_condition} lighting). Identified {suspicious_count} suspicious indicator(s)."
    )

    scan = Scan(
        user_id=current_user.id,
        scan_type=scan_type,
        scanning_mode="online" if scanning_mode == "online" else "offline",
        location_label=location_label or None,
        lighting_condition=lighting_condition,
        suspicious_count=suspicious_count,
        max_confidence=round(max_conf, 2),
        inspection_summary=summary,
        final_safety_status=final_status,
    )
    db.session.add(scan)
    db.session.flush()

    for det in detections:
        finding = ScanFinding(
            scan_id=scan.id,
            object_label=str(det.get("label", "Suspicious Indicator"))[:120],
            detection_method=str(det.get("method", "opencv_cv"))[:80],
            confidence=float(det.get("confidence", 0.0)),
            bbox_json=json.dumps(det.get("bbox", [])),
            details=str(det.get("details", "Detected during live scanner inspection.")),
        )
        db.session.add(finding)

    db.session.commit()
    return jsonify({
        "scan_id": scan.id,
        "scan_code": scan.scan_code,
        "suspicious_count": suspicious_count,
        "final_safety_status": final_status,
    })


@scanner_bp.route("/api/scan/images", methods=["POST"])
@login_required
def inspect_uploaded_images():
    """
    Analyze one or multiple uploaded/captured photographs individually.
    Saves originals privately per user and generates annotated inspection images.
    """
    files = request.files.getlist("images")
    if not files or all(f.filename == "" for f in files):
        return jsonify({"error": "Please select or capture at least one image."}), 400

    location_label = (request.form.get("location_label") or "").strip()[:120]
    inspection_mode = request.form.get("inspection_mode", "image_upload")
    lighting_condition = request.form.get("lighting_condition", "normal")
    scanning_mode = request.form.get("scanning_mode", "offline")
    brightness = float(request.form.get("brightness", 1.0))
    contrast = float(request.form.get("contrast", 1.0))
    use_ai = request.form.get("use_ai", "false").lower() == "true" and scanning_mode == "online"

    sensitivity = (
        current_user.preferences.sensitivity_level
        if current_user.preferences
        else "standard"
    )
    detector = CameraDetector(
        gemini_api_key=current_app.config.get("GEMINI_API_KEY", ""),
        gemini_model=current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash"),
        yolo_model_path=current_app.config.get("YOLO_MODEL_PATH", ""),
    )

    upload_dir = os.path.abspath(current_app.config["UPLOAD_FOLDER"])
    os.makedirs(upload_dir, exist_ok=True)

    per_image_results = []
    all_findings_records = []
    total_suspicious = 0
    max_confidence = 0.0

    for file in files:
        if not file or not file.filename or not _allowed_image(file.filename):
            continue

        unique_prefix = f"u{current_user.id}_{uuid.uuid4().hex[:10]}"
        clean_name = secure_filename(file.filename)
        saved_name = f"{unique_prefix}_{clean_name}"
        saved_path = os.path.abspath(os.path.join(upload_dir, saved_name))
        if not saved_path.startswith(upload_dir + os.sep):
            continue
        file.save(saved_path)

        annotated_name = f"annotated_{saved_name}.jpg"
        annotated_path = os.path.abspath(os.path.join(upload_dir, annotated_name))

        analysis = detector.analyze_image_file(
            image_path=saved_path,
            annotated_output_path=annotated_path,
            inspection_mode=inspection_mode,
            lighting_condition=lighting_condition,
            brightness=brightness,
            contrast=contrast,
            sensitivity=sensitivity,
            use_gemini_vision=use_ai,
        )

        detections = analysis.get("detections", [])
        total_suspicious += len(detections)
        img_max_conf = max((float(d.get("confidence", 0)) for d in detections), default=0.0)
        max_confidence = max(max_confidence, img_max_conf)

        if detections:
            for d in detections:
                all_findings_records.append(
                    ScanFinding(
                        image_filename=saved_name,
                        annotated_filename=annotated_name,
                        object_label=d["label"][:120],
                        detection_method=d["method"][:80],
                        confidence=float(d["confidence"]),
                        bbox_json=json.dumps(d.get("bbox", [])),
                        details=d["details"],
                    )
                )
        else:
            all_findings_records.append(
                ScanFinding(
                    image_filename=saved_name,
                    annotated_filename=annotated_name,
                    object_label="No Suspicious Camera Indicator",
                    detection_method=inspection_mode,
                    confidence=0.0,
                    bbox_json="[]",
                    details=analysis.get(
                        "summary",
                        "Image inspected via computer vision; no suspicious lens or IR indicators detected.",
                    ),
                )
            )

        per_image_results.append({
            "original_filename": file.filename,
            "image_url": f"/private-upload/{saved_name}",
            "annotated_url": f"/private-upload/{annotated_name}",
            "status": "Suspicious Indicators Found" if detections else "No Camera Indicators",
            "suspicious_count": len(detections),
            "max_confidence": round(img_max_conf, 2),
            "detections": detections,
            "summary": analysis.get("summary", ""),
            "ai_notes": analysis.get("ai_notes"),
        })

    if not per_image_results:
        return jsonify({"error": "No valid image files (png, jpg, jpeg, webp, bmp) were uploaded."}), 400

    final_status = _build_safety_declaration(total_suspicious)
    scan_summary = (
        f"Inspected {len(per_image_results)} photograph(s) using {inspection_mode} "
        f"({scanning_mode} mode). Found {total_suspicious} suspicious indicator(s)."
    )

    scan = Scan(
        user_id=current_user.id,
        scan_type=inspection_mode,
        scanning_mode="online" if scanning_mode == "online" else "offline",
        location_label=location_label or None,
        lighting_condition=lighting_condition,
        suspicious_count=total_suspicious,
        max_confidence=round(max_confidence, 2),
        inspection_summary=scan_summary,
        final_safety_status=final_status,
    )
    db.session.add(scan)
    db.session.flush()

    for f_rec in all_findings_records:
        f_rec.scan_id = scan.id
        db.session.add(f_rec)

    db.session.commit()

    return jsonify({
        "scan_id": scan.id,
        "scan_code": scan.scan_code,
        "total_images": len(per_image_results),
        "total_suspicious": total_suspicious,
        "final_safety_status": final_status,
        "results": per_image_results,
    })


@scanner_bp.route("/api/scan/network", methods=["POST"])
@login_required
def run_online_network_scan():
    """
    Perform real local Wi-Fi / LAN network inspection using socket, ARP table,
    OUI MAC vendor lookup, and camera-port probing (RTSP/HTTP/ONVIF).
    """
    payload = request.get_json(silent=True) or {}
    location_label = (payload.get("location_label") or "").strip()[:120]

    analyzer = NetworkAnalyzer()
    report = analyzer.scan_local_network()

    devices = report.get("devices", [])
    suspicious_devices = [d for d in devices if d.get("is_suspicious")]
    suspicious_count = len(suspicious_devices)
    final_status = _build_safety_declaration(suspicious_count)

    scan = Scan(
        user_id=current_user.id,
        scan_type="online_network",
        scanning_mode="online",
        location_label=location_label or None,
        lighting_condition="n/a",
        suspicious_count=suspicious_count,
        max_confidence=90.0 if suspicious_count > 0 else 0.0,
        inspection_summary=report.get("summary", ""),
        final_safety_status=final_status,
    )
    db.session.add(scan)
    db.session.flush()

    for dev in devices:
        nd = NetworkDevice(
            scan_id=scan.id,
            device_name=dev.get("device_name", "Unknown Device")[:160],
            ip_address=dev.get("ip_address", "0.0.0.0")[:45],
            mac_address=(dev.get("mac_address") or "")[:32] or None,
            manufacturer=(dev.get("manufacturer") or "Unknown")[:120],
            device_type=dev.get("device_type", "Network Host")[:80],
            network_status=dev.get("network_status", "Online")[:40],
            is_suspicious=bool(dev.get("is_suspicious")),
            suspicion_reason=dev.get("suspicion_reason"),
            open_ports=",".join(str(p) for p in dev.get("open_ports", []))[:160],
        )
        db.session.add(nd)

    db.session.commit()

    return jsonify({
        "scan_id": scan.id,
        "scan_code": scan.scan_code,
        "network_info": report.get("network_info", {}),
        "devices": devices,
        "suspicious_count": suspicious_count,
        "final_safety_status": final_status,
        "summary": report.get("summary", ""),
    })
