import tempfile
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

from app.core.config import settings
from app.db.base import Base
from tests.conftest import API, alembic_config


def test_migration_matches_models_and_downgrades():
    with tempfile.TemporaryDirectory() as tmp:
        url = f"sqlite:///{(Path(tmp) / 'm.db').as_posix()}"
        cfg = alembic_config(url)
        command.upgrade(cfg, "head")
        eng = create_engine(url)
        with eng.connect() as conn:
            diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert diff == [], f"Models and migrations differ: {diff}"
        command.downgrade(cfg, "base")
        eng.dispose()


def test_login_rate_limit(client, org, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "login_per_minute", 3)
    codes = [client.post(f"{API}/auth/login", json={"email": "citizen@test.local", "password": "x" * 8}).status_code
             for _ in range(5)]
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429
    r = client.post(f"{API}/auth/login", json={"email": "citizen@test.local", "password": "x" * 8})
    assert r.json()["error"]["code"] == "rate_limited" and "Retry-After" in r.headers
