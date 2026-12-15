"""
backend/app.py
Flask application factory for PrivacyGuard.
Configures SQLAlchemy, Flask-Login, security headers, localization context, and blueprints.
"""

from flask import Flask, session
from flask_login import LoginManager, current_user

from config.settings import Config
from database.models import User, db
from localization.translations import get_translations


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the PrivacyGuard Flask application."""
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static",
    )
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    Config.ensure_directories()

    # Initialize database
    db.init_app(app)

    # Initialize Flask-Login
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access PrivacyGuard."
    login_manager.login_message_category = "warning"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    # Inject translations & active language into all Jinja2 templates
    @app.context_processor
    def inject_i18n():
        lang = "en"
        if current_user.is_authenticated and current_user.preferred_language:
            lang = current_user.preferred_language
        elif "lang" in session:
            lang = session["lang"]
        return {
            "t": get_translations(lang),
            "current_lang": lang,
            "supported_languages": Config.SUPPORTED_LANGUAGES,
            "app_name": Config.APP_NAME,
            "app_title": Config.APP_TITLE,
        }

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Register modular blueprints
    from auth.routes import auth_bp
    from backend.dashboard_routes import dashboard_bp
    from backend.scanner_routes import scanner_bp
    from chatbot.routes import chatbot_bp
    from pdf_reports.routes import reports_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(scanner_bp)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(reports_bp)

    # Auto-create tables on first launch if database is reachable
    with app.app_context():
        db.create_all()

    return app
