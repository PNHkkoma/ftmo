import os

from app.config import Settings

# Tests must never load the deployment's credentials or trading mode from .env.
# Test-only secrets and the in-memory database below are the only persistence.
Settings.model_config["env_file"] = None

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["API_SHARED_SECRET"] = "test-only-secret-that-is-longer-than-32-bytes"
os.environ["ADMIN_SECRET"] = "test-only-admin-secret-longer-than-32-bytes"
os.environ["TRADE_HMAC_SECRET"] = "test-only-trade-secret-longer-than-32-bytes"


def pytest_configure() -> None:
    from app.db import models  # noqa: F401
    from app.db.session import Base, engine

    Base.metadata.create_all(bind=engine)
