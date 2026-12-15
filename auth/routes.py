"""
auth/routes.py
Authentication, registration, password reset, session management,
and user account settings routes for PrivacyGuard.
"""

from datetime import datetime, timedelta, timezone
import re
import secrets
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from database.models import User, UserPreference, db

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")


@auth_bp.route("/")
def welcome():
    """First screen: Welcome page. Redirects to dashboard if already authenticated."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))
    return render_template("welcome.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """New user registration collecting full name, email, mobile, password, confirm password."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        mobile_number = request.form.get("mobile_number", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Validate inputs
        if not full_name or len(full_name) < 2:
            flash("Please enter your full name (at least 2 characters).", "danger")
            return render_template("register.html")

        if not EMAIL_REGEX.match(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html")

        if not MOBILE_REGEX.match(mobile_number):
            flash("Please enter a valid mobile number (7–20 digits).", "danger")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Password and Confirm Password do not match.", "danger")
            return render_template("register.html")

        existing = User.query.filter_by(email=email).first()
        if existing:
            flash("An account with this email address already exists. Please log in.", "warning")
            return redirect(url_for("auth.login"))

        user = User(
            full_name=full_name,
            email=email,
            mobile_number=mobile_number,
            preferred_language=session.get("lang", "en"),
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        pref = UserPreference(user_id=user.id)
        db.session.add(pref)
        db.session.commit()

        flash("Registration successful. Please log in with your credentials.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate existing users with hashed password verification."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email address or password.", "danger")
            return render_template("login.html")

        login_user(user, remember=remember)
        session["lang"] = user.preferred_language
        session.permanent = True

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("dashboard.home"))

    return render_template("login.html")


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Generate a time-limited password reset token for a registered account."""
    reset_link = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        mobile = request.form.get("mobile_number", "").strip()
        user = User.query.filter_by(email=email).first()

        if user and user.mobile_number.strip() == mobile:
            token = secrets.token_urlsafe(32)
            user.reset_token = token
            user.reset_token_expires = (
                datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
            )
            db.session.commit()
            reset_link = url_for("auth.reset_password", token=token, _external=True)
            flash(
                "Verification succeeded. Use the secure reset link below within 30 minutes.",
                "success",
            )
        else:
            flash("Email and registered mobile number did not match an account.", "danger")

    return render_template("forgot_password.html", reset_link=reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    """Verify reset token and update password hash."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    user = User.query.filter_by(reset_token=token).first()
    if not user or not user.reset_token_expires or user.reset_token_expires < now:
        flash("Password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        if len(password) < 8:
            flash("New password must be at least 8 characters long.", "danger")
            return render_template("reset_password.html", token=token)
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token)

        user.set_password(password)
        user.reset_token = None
        user.reset_token_expires = None
        db.session.commit()

        flash("Your password has been reset. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html", token=token)


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    """Log out user and clear session."""
    logout_user()
    session.clear()
    flash("You have been securely logged out.", "info")
    return redirect(url_for("auth.welcome"))


@auth_bp.route("/account/update-profile", methods=["POST"])
@login_required
def update_profile():
    """Update authenticated user's profile details."""
    full_name = request.form.get("full_name", "").strip()
    mobile_number = request.form.get("mobile_number", "").strip()
    if len(full_name) < 2 or not MOBILE_REGEX.match(mobile_number):
        flash("Please enter a valid name and mobile number.", "danger")
        return redirect(url_for("dashboard.settings"))

    current_user.full_name = full_name
    current_user.mobile_number = mobile_number
    db.session.commit()
    flash("Profile updated successfully.", "success")
    return redirect(url_for("dashboard.settings"))


@auth_bp.route("/account/change-password", methods=["POST"])
@login_required
def change_password():
    """Allow logged-in user to change their password."""
    current_pw = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm_pw = request.form.get("confirm_password", "")

    if not current_user.check_password(current_pw):
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("dashboard.settings"))

    if len(new_pw) < 8:
        flash("New password must be at least 8 characters long.", "danger")
        return redirect(url_for("dashboard.settings"))

    if new_pw != confirm_pw:
        flash("New password and confirmation do not match.", "danger")
        return redirect(url_for("dashboard.settings"))

    current_user.set_password(new_pw)
    db.session.commit()
    flash("Password changed successfully.", "success")
    return redirect(url_for("dashboard.settings"))


@auth_bp.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    """Allow user to permanently delete their own account and all associated data."""
    password = request.form.get("confirm_delete_password", "")
    if not current_user.check_password(password):
        flash("Incorrect password. Account deletion cancelled.", "danger")
        return redirect(url_for("dashboard.settings"))

    user = User.query.get_or_404(current_user.id)
    logout_user()
    db.session.delete(user)
    db.session.commit()
    session.clear()
    flash("Your account and all scan records have been permanently deleted.", "info")
    return redirect(url_for("auth.welcome"))
