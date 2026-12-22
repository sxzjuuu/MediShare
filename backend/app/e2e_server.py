"""Serve an isolated, disposable SQLite database for browser tests."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    import uvicorn

    with TemporaryDirectory(prefix="medishare-e2e-", ignore_cleanup_errors=True) as path:
        os.environ["MEDISHARE_DB"] = str(Path(path) / "browser.db")
        os.environ["MEDISHARE_ORIGIN"] = "http://localhost:5174"
        os.environ["MEDISHARE_MODE"] = "demo"
        os.environ["MEDISHARE_DEMO_PASSWORD"] = "MediShareDemo!2026"
        from alembic.config import Config
        from sqlalchemy.orm import Session

        from alembic import command

        from . import inventory_api
        from .db import engine
        from .seed import seed

        inventory_api.STORAGE = Path(path)
        command.upgrade(Config("alembic.ini"), "head")
        with Session(engine) as db:
            seed(db)
        uvicorn.run("app.main:app", host="localhost", port=8001)
        engine.dispose()
