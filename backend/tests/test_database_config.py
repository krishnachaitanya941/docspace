from pathlib import Path

import pytest

from app import create_app
from app.models import db


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_postgresql_url_configures_psycopg_without_connecting(monkeypatch, tmp_path, scheme):
    monkeypatch.setenv("DOCSPACE_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-signing-secret-for-config-check")
    monkeypatch.setenv(
        "DATABASE_URL",
        f"{scheme}://reader:p%40ss%2Fword@neon.example:5432/docspace?sslmode=require&channel_binding=require",
    )
    sqlite_path = tmp_path / "unused" / "local.sqlite"
    monkeypatch.setenv("DATABASE_PATH", str(sqlite_path))
    monkeypatch.setattr(db, "create_all", lambda: None)

    app = create_app({"TESTING": True})
    with app.app_context():
        engine = db.engine
        assert (engine.dialect.name, engine.dialect.driver) == ("postgresql", "psycopg")
        assert (engine.url.username, engine.url.password) == ("reader", "p@ss/word")
        assert (engine.url.host, engine.url.port, engine.url.database) == ("neon.example", 5432, "docspace")
        assert dict(engine.url.query) == {"sslmode": "require", "channel_binding": "require"}
    assert app.config["SQLALCHEMY_ENGINE_OPTIONS"]["pool_pre_ping"] is True
    assert not sqlite_path.parent.exists()


def test_default_database_is_local_sqlite(monkeypatch, tmp_path):
    monkeypatch.delenv("DOCSPACE_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    monkeypatch.setattr("flask.Flask.auto_find_instance_path", lambda self: str(tmp_path / "instance"))

    app = create_app({"TESTING": True})
    with app.app_context():
        assert db.engine.dialect.name == "sqlite"
        assert Path(db.engine.url.database) == tmp_path / "instance" / "docspace.sqlite"
        db.engine.dispose()
    assert app.test_client().get("/api/health").json == {"status": "ok"}


def test_app_override_keeps_sqlite_tests_isolated_from_database_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://database.example/docspace")
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        assert db.engine.dialect.name == "sqlite"


def test_production_requires_database_url(monkeypatch):
    monkeypatch.setenv("DOCSPACE_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-signing-secret-for-config-check")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="Set DATABASE_URL"):
        create_app()


def test_invalid_database_url_reports_configuration_error(monkeypatch):
    monkeypatch.delenv("DOCSPACE_ENV", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://reader:secret@database.example:not-a-port/docspace")
    with pytest.raises(RuntimeError, match="DATABASE_URL is not a valid") as error:
        create_app()
    assert "secret" not in str(error.value)
