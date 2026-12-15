"""
pdf_reports/routes.py
Routes for generating and downloading private per-user PDF scan reports.
"""

import os
import uuid
from flask import Blueprint, abort, current_app, render_template, send_file
from flask_login import current_user, login_required

from database.models import Report, Scan, db
from pdf_reports.report_generator import generate_scan_pdf

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/reports")
@login_required
def list_reports():
    """Display generated PDF reports and scans available for PDF export."""
    scans = (
        Scan.query.filter_by(user_id=current_user.id)
        .order_by(Scan.created_at.desc())
        .all()
    )
    reports = (
        Report.query.filter_by(user_id=current_user.id)
        .order_by(Report.generated_at.desc())
        .all()
    )
    return render_template("reports.html", scans=scans, reports=reports)


@reports_bp.route("/reports/generate/<int:scan_id>")
@login_required
def download_scan_report(scan_id: int):
    """Generate (or regenerate) and download a PDF report for a scan owned by current_user."""
    scan = Scan.query.filter_by(id=scan_id, user_id=current_user.id).first_or_404()

    reports_dir = os.path.abspath(current_app.config["REPORTS_FOLDER"])
    os.makedirs(reports_dir, exist_ok=True)

    report_code = f"PG-{scan.scan_code}-{uuid.uuid4().hex[:6].upper()}"
    filename = f"{report_code}.pdf"
    pdf_path = os.path.abspath(os.path.join(reports_dir, filename))

    if not pdf_path.startswith(reports_dir + os.sep):
        abort(400)

    user_info = {
        "full_name": current_user.full_name,
        "email": current_user.email,
    }
    scan_data = {
        "scan_code": scan.scan_code,
        "scan_date": scan.created_at.strftime("%Y-%m-%d"),
        "scan_time": scan.created_at.strftime("%H:%M:%S UTC"),
        "scan_type": scan.scan_type,
        "scanning_mode": scan.scanning_mode,
        "location_label": scan.location_label,
        "lighting_condition": scan.lighting_condition,
        "suspicious_count": scan.suspicious_count,
        "max_confidence": scan.max_confidence,
        "inspection_summary": scan.inspection_summary,
        "final_safety_status": scan.final_safety_status,
    }
    findings = [
        {
            "object_label": f.object_label,
            "detection_method": f.detection_method,
            "confidence": f.confidence,
            "details": f.details,
        }
        for f in scan.findings
    ]
    net_devices = [
        {
            "device_name": d.device_name,
            "ip_address": d.ip_address,
            "mac_address": d.mac_address,
            "manufacturer": d.manufacturer,
            "is_suspicious": d.is_suspicious,
            "suspicion_reason": d.suspicion_reason,
        }
        for d in scan.network_devices
    ]

    generate_scan_pdf(
        output_path=pdf_path,
        report_code=report_code,
        user_info=user_info,
        scan_data=scan_data,
        findings=findings,
        network_devices=net_devices,
    )

    rep = Report(
        report_code=report_code,
        scan_id=scan.id,
        user_id=current_user.id,
        file_path=filename,
    )
    db.session.add(rep)
    db.session.commit()

    return send_file(
        pdf_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"PrivacyGuard_Report_{scan.scan_code}.pdf",
    )
