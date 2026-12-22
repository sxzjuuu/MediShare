import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, update
from sqlalchemy.orm import DeclarativeBase, Session

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
STORAGE = ROOT / "storage"


def now():
    return datetime.now(UTC).isoformat(timespec="microseconds")


def db_url():
    configured = os.getenv("MEDISHARE_DB", "storage/medishare-demo.db")
    if "://" in configured:
        return configured
    path = ROOT / configured
    path.parent.mkdir(parents=True, exist_ok=True)
    return "sqlite:///" + path.as_posix()


class Base(DeclarativeBase):
    pass


def make_engine(url):
    sqlite = url.startswith("sqlite")
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 15} if sqlite else {})
    if sqlite:

        @event.listens_for(engine, "connect")
        def configure(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


engine = make_engine(db_url())


def session() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as db:
        yield db


def serialize_writes(db):
    from .models import WriteLock

    # Take the lock before reading business state. Inventory and the ledger share one commit boundary.
    db.execute(update(WriteLock).where(WriteLock.id == 1).values(id=1))


def record(row):
    return {col.key: getattr(row, col.key) for col in row.__table__.columns}
