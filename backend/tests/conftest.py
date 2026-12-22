import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import inventory_api, security
from app.db import Base, make_engine, session
from app.main import app
from app.models import Policy, WriteLock
from app.seed import seed


@pytest.fixture(scope="module")
def runtime(tmp_path_factory):
    directory = tmp_path_factory.mktemp("medishare-api")
    engine = make_engine("sqlite:///" + (directory / "test.db").as_posix())
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([WriteLock(id=1), Policy(id=1, min_days=14, transit_days=2, require_seal=True)])
        db.commit()
        seed(db)

    def isolated():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    previous = inventory_api.STORAGE
    inventory_api.STORAGE = directory
    app.dependency_overrides[session] = isolated
    yield engine
    inventory_api.STORAGE = previous
    app.dependency_overrides.clear()
    engine.dispose()


def signed_in(role):
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login", json={"email": f"{role}@medishare.test", "password": "MediShareDemo!2026"}
    )
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = client.cookies["medishare_csrf"]
    return client


@pytest.fixture(scope="module")
def clients(runtime):
    with security.attempt_lock:
        security.attempts.clear()
    return {role: signed_in(role) for role in ("admin", "donor", "recipient", "verifier")}
