"""Point d'entree principal de l'application StudentFlow (Flask + SocketIO + Redis)."""

from typing import Optional
import redis
from flask import Flask, g, redirect, send_from_directory

from backend.api.auth_routes import auth_bp
from backend.api.calendar_routes import calendar_bp
from backend.api.comment_routes import comment_bp
from backend.api.invitation_routes import invitation_bp
from backend.api.notification_routes import notification_bp
from backend.api.project_routes import project_bp
from backend.api.statistics_routes import statistics_bp
from backend.api.task_routes import task_bp
from backend.api.user_routes import user_bp
from backend.config import Config
from backend.database.redis_client import check_redis_health, init_redis
from backend.realtime.socket_events import socketio
from backend.utils.decorators import load_session_into_g
from backend.utils.response import error_response, success_response


def create_app(custom_redis: Optional[redis.Redis] = None) -> Flask:
    """Factory Flask permettant d'injecter un client Redis (production ou tests)."""
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)

    init_redis(custom_redis)
    socketio.init_app(app, async_mode=Config.SOCKETIO_ASYNC_MODE)

    @app.before_request
    def _before_request():
        load_session_into_g()

    # Enregistrement des Blueprints API REST
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(project_bp)
    app.register_blueprint(invitation_bp)
    app.register_blueprint(task_bp)
    app.register_blueprint(comment_bp)
    app.register_blueprint(calendar_bp)
    app.register_blueprint(notification_bp)
    app.register_blueprint(statistics_bp)

    # Route de sante (verification serveur + Redis)
    @app.get("/api/health")
    def health():
        redis_ok = check_redis_health()
        status_code = 200 if redis_ok else 503
        return success_response(
            data={"status": "ok" if redis_ok else "degraded", "redis": redis_ok},
            status_code=status_code,
        )

    # --- Routes des pages HTML (Frontend separe) ---
    public_pages = {
        "/login": "login.html",
        "/register": "register.html",
    }
    private_pages = {
        "/dashboard": "dashboard.html",
        "/projects": "projects.html",
        "/project": "project_detail.html",
        "/tasks": "tasks.html",
        "/calendar": "calendar.html",
        "/notifications": "notifications.html",
        "/profile": "profile.html",
    }

    @app.get("/")
    def root():
        return redirect("/dashboard" if g.current_user_id else "/login")

    def _serve_public(filename: str):
        if g.current_user_id:
            return redirect("/dashboard")
        return send_from_directory(Config.HTML_DIR, filename)

    def _serve_private(filename: str):
        if not g.current_user_id:
            return redirect("/login")
        return send_from_directory(Config.HTML_DIR, filename)

    for route_path, html_file in public_pages.items():
        app.add_url_rule(
            route_path,
            endpoint=f"page_{route_path.strip('/')}",
            view_func=lambda f=html_file: _serve_public(f),
        )

    for route_path, html_file in private_pages.items():
        app.add_url_rule(
            route_path,
            endpoint=f"page_{route_path.strip('/')}",
            view_func=lambda f=html_file: _serve_private(f),
        )

    # --- Fichiers statiques CSS / JS / Assets ---
    @app.get("/css/<path:filename>")
    def serve_css(filename: str):
        return send_from_directory(Config.CSS_DIR, filename)

    @app.get("/js/<path:filename>")
    def serve_js(filename: str):
        return send_from_directory(Config.JS_DIR, filename)

    @app.get("/assets/<path:filename>")
    def serve_assets(filename: str):
        return send_from_directory(Config.ASSETS_DIR, filename)

    # --- Gestion globale des erreurs ---
    @app.errorhandler(404)
    def not_found(_err):
        return error_response("Ressource introuvable.", 404)

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return error_response("Methode HTTP non autorisee.", 405)

    @app.errorhandler(500)
    def internal_error(_err):
        return error_response("Erreur interne du serveur.", 500)

    return app


if __name__ == "__main__":
    application = create_app()
    socketio.run(
        application,
        host=Config.HOST,
        port=Config.PORT,
        debug=Config.DEBUG,
        allow_unsafe_werkzeug=True,
    )
