import os
import secrets
import sqlite3
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy import event
from sqlalchemy.engine import Engine, URL, make_url
from sqlalchemy.exc import ArgumentError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .models import RevokedToken, db

jwt = JWTManager()


@event.listens_for(Engine, "connect")
def configure_sqlite(connection, _):
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA journal_mode=WAL")


@jwt.token_in_blocklist_loader
def token_revoked(_, payload):
    return db.session.get(RevokedToken, payload["jti"]) is not None


def configure_database(app, production):
    if "SQLALCHEMY_DATABASE_URI" in app.config:
        return

    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        scheme, _, address = database_url.partition("://")
        if scheme not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise RuntimeError("DATABASE_URL must be a PostgreSQL connection URL.")
        try:
            url = make_url(f"postgresql+psycopg://{address}")
        except (ArgumentError, ValueError):
            raise RuntimeError("DATABASE_URL is not a valid PostgreSQL connection URL.") from None
        app.config["SQLALCHEMY_DATABASE_URI"] = url
        app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", {}).setdefault("pool_pre_ping", True)
        return

    if production:
        raise RuntimeError("Set DATABASE_URL to a PostgreSQL connection URL in production.")
    path = Path(os.getenv("DATABASE_PATH", Path(app.instance_path) / "docspace.sqlite")).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = URL.create("sqlite", database=str(path))


def create_app(overrides=None):
    app = Flask(__name__)
    production = os.getenv("DOCSPACE_ENV") == "production"
    secret = os.getenv("JWT_SECRET_KEY")
    if production and (not secret or len(secret) < 32):
        raise RuntimeError("Set JWT_SECRET_KEY to a random secret of at least 32 characters.")

    app.config.from_mapping(
        JWT_SECRET_KEY=secret or secrets.token_hex(32),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(days=7),
        MAX_CONTENT_LENGTH=24 * 1024 * 1024,
    )
    app.config.update(overrides or {})
    configure_database(app, production)
    if os.getenv("TRUST_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    origins = os.getenv("CORS_ORIGINS", "" if production else "http://localhost:5173,http://127.0.0.1:5173")
    CORS(app, resources={r"/api/*": {"origins": [origin.strip() for origin in origins.split(",") if origin.strip()]}})
    db.init_app(app)
    jwt.init_app(app)

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.after_request
    def prevent_cache(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    for callback, code in (
        (jwt.unauthorized_loader, 401),
        (jwt.invalid_token_loader, 401),
        (jwt.expired_token_loader, 401),
        (jwt.revoked_token_loader, 401),
    ):
        callback(lambda *args, status=code: (jsonify(error="Please sign in again."), status))

    @app.get("/api/health")
    def health():
        db.session.execute(db.select(1))
        return {"status": "ok"}

    from .auth import auth
    from .documents import documents
    from .history import history
    app.register_blueprint(auth)
    app.register_blueprint(documents)
    app.register_blueprint(history)
    if app.config.get("RATELIMIT_ENABLED", True):
        limiter = Limiter(get_remote_address, app=app, storage_uri="memory://")
        for endpoint, limit in (("auth.register", "10 per minute"), ("auth.login", "15 per minute")):
            app.view_functions[endpoint] = limiter.limit(limit)(app.view_functions[endpoint])

    with app.app_context():
        db.create_all()

    return app
