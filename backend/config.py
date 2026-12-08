"""Configuration centralisee de l'application StudentFlow."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)


class Config:
    """Parametres principaux charges depuis les variables d'environnement."""

    SECRET_KEY = os.getenv("SECRET_KEY", "studentflow-dev-secret-key")
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "5000"))
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"

    # Configuration Redis
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None

    # Securite des sessions et cookies
    SESSION_COOKIE_NAME = "studentflow_session"
    SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "604800"))  # 7 jours
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # WebSocket / Socket.IO
    SOCKETIO_ASYNC_MODE = os.getenv("SOCKETIO_ASYNC_MODE", "threading")

    # Dossiers Frontend strictement separes
    FRONTEND_DIR = BASE_DIR / "frontend"
    HTML_DIR = FRONTEND_DIR / "html"
    CSS_DIR = FRONTEND_DIR / "css"
    JS_DIR = FRONTEND_DIR / "js"
    ASSETS_DIR = FRONTEND_DIR / "assets"
