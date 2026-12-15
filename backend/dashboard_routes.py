"""
backend/dashboard_routes.py
Main dashboard, scan history, scan details, language settings,
account preferences, and help/instructions routes.
"""

import os
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_login import current_user, login_required

from config.settings import Config
from database.models import Report, Scan, UserPreference, db

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def home():
    """Main user dashboard displaying scan summaries, mode status, and quick navigation."""
    user_scans = (
        Scan.query.filter_by(user_id=current_user.id)
        .order_by(Scan.created_at.desc())
        .all()
    )
    total_scans = len(user_scans)
    suspicious_total = sum(s.suspicious_count for s in user_scans)
    last_scan = user_scans[0] if user_scans else None
    recent_scans = user_scans[:5]
    prefs = current_user.preferences

    return render_template(
        "dashboard.html",
        total_scans=total_scans,
        suspicious_total=suspicious_total,
        last_scan=last_scan,
        recent_scans=recent_scans,
        prefs=prefs,
    )


@dashboard_bp.route("/history")
@login_required
def history():
    """View all saved scans belonging strictly to the logged-in user."""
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
    return render_template("history.html", scans=scans, reports=reports)


@dashboard_bp.route("/history/<int:scan_id>")
@login_required
def scan_detail(scan_id: int):
    """View detailed inspection results for a single scan owned by current_user."""
    scan = Scan.query.filter_by(id=scan_id, user_id=current_user.id).first_or_404()
    return render_template("scan_detail.html", scan=scan)


@dashboard_bp.route("/history/<int:scan_id>/delete", methods=["POST"])
@login_required
def delete_scan(scan_id: int):
    """Delete a scan and its associated findings/files belonging to current_user."""
    scan = Scan.query.filter_by(id=scan_id, user_id=current_user.id).first_or_404()

    # Clean up private uploaded & annotated images for this scan
    upload_dir = os.path.abspath(current_app.config["UPLOAD_FOLDER"])
    for finding in scan.findings:
        for fname in (finding.image_filename, finding.annotated_filename):
            if fname:
                safe_path = os.path.abspath(os.path.join(upload_dir, fname))
                if safe_path.startswith(upload_dir + os.sep) and os.path.exists(safe_path):
                    os.remove(safe_path)

    db.session.delete(scan)
    db.session.commit()
    flash("Scan record deleted from your history.", "info")
    return redirect(url_for("dashboard.history"))


@dashboard_bp.route("/private-upload/<path:filename>")
@login_required
def serve_private_upload(filename: str):
    """
    Serve uploaded/annotated inspection images strictly to the owning user.
    Enforces path confinement and ownership verification via ScanFinding -> Scan.user_id.
    """
    from database.models import ScanFinding

    finding = (
        ScanFinding.query.join(Scan)
        .filter(
            Scan.user_id == current_user.id,
            (ScanFinding.image_filename == filename)
            | (ScanFinding.annotated_filename == filename),
        )
        .first()
    )
    if not finding:
        abort(403)

    upload_dir = os.path.abspath(current_app.config["UPLOAD_FOLDER"])
    safe_target = os.path.abspath(os.path.join(upload_dir, filename))
    if not safe_target.startswith(upload_dir + os.sep) or not os.path.exists(safe_target):
        abort(404)

    return send_from_directory(upload_dir, filename)


@dashboard_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    """Manage user preferences, language selection, profile, and password."""
    prefs = current_user.preferences
    if not prefs:
        prefs = UserPreference(user_id=current_user.id)
        db.session.add(prefs)
        db.session.commit()

    if request.method == "POST":
        lang = request.form.get("preferred_language", "en")
        if lang in Config.SUPPORTED_LANGUAGES:
            current_user.preferred_language = lang
            session["lang"] = lang

        default_mode = request.form.get("default_mode", "auto")
        if default_mode in ("auto", "online", "offline"):
            prefs.default_mode = default_mode

        sensitivity = request.form.get("sensitivity_level", "standard")
        if sensitivity in ("standard", "high"):
            prefs.sensitivity_level = sensitivity

        prefs.auto_flashlight = bool(request.form.get("auto_flashlight"))
        prefs.low_light_enhancement = bool(request.form.get("low_light_enhancement"))

        db.session.commit()
        flash("Settings and preferences saved.", "success")
        return redirect(url_for("dashboard.settings"))

    return render_template(
        "settings.html",
        prefs=prefs,
        languages=Config.SUPPORTED_LANGUAGES,
    )


@dashboard_bp.route("/api/set-language", methods=["POST"])
def set_language():
    """Update preferred UI language in session and user account if authenticated."""
    data = request.get_json(silent=True) or {}
    lang = data.get("language", "en")
    if lang not in Config.SUPPORTED_LANGUAGES:
        return jsonify({"error": "Unsupported language"}), 400

    session["lang"] = lang
    if current_user.is_authenticated:
        current_user.preferred_language = lang
        db.session.commit()

    return jsonify({"status": "ok", "language": lang})


@dashboard_bp.route("/help")
@login_required
def help_page():
    """Display comprehensive instructions and inspection guidance."""
    return render_template("help.html")
