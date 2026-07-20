import os
from flask import Flask, url_for, request, session
from .config import Config
from .extensions import csrf, mail
from .routes.travel import travel_bp
from .routes.main import main_bp
from .routes.event import event_bp
from .routes.participant import participant_bp
from .routes.dashboard import dashboard_bp
from .routes.carpool import carpool_bp
from .routes.message import message_bp
from .routes.export import export_bp
from .routes.auth import auth_bp
from .routes.profile import profile_bp
from app.routes.settings import settings_bp
from .supabase_client import get_supabase

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["WTF_CSRF_ENABLED"] = False

    app.config["MAIL_SERVER"] = "smtp.gmail.com"
    app.config["MAIL_PORT"] = 587
    app.config["MAIL_USE_TLS"] = True
    app.config["MAIL_USE_SSL"] = False
    app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
    app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
    app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_DEFAULT_SENDER", os.getenv("MAIL_USERNAME"))

    csrf.init_app(app)
    mail.init_app(app)

    app.register_blueprint(main_bp)
    app.register_blueprint(event_bp, url_prefix="/event")
    app.register_blueprint(participant_bp, url_prefix="/participants")
    app.register_blueprint(dashboard_bp, url_prefix="/dashboard")
    app.register_blueprint(travel_bp, url_prefix="/travel")
    app.register_blueprint(carpool_bp, url_prefix="/carpool")
    app.register_blueprint(message_bp, url_prefix="/messages")
    app.register_blueprint(export_bp, url_prefix="/export")
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(profile_bp)
    app.register_blueprint(settings_bp, url_prefix="/settings")

    @app.context_processor
    def inject_globals():
        # True for both Supabase-token logins and password-hash logins.
        logged_in = bool(session.get("supabase_access_token") or session.get("user_id"))
        user_email = session.get("user_email", "")
        return {
            "event_id": session.get("event_id"),
            "logged_in": logged_in,
            "user_email": user_email,
        }

    return app