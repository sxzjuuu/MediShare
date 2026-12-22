from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier
from uuid import uuid4

from conftest import signed_in
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import ocr, rules
from app.main import app
from app.models import Batch, Organization

API = "/api/v1"


def post(client, path, body=None, code=200, **kwargs):
    response = client.post(API + path, json=body, **kwargs)
    assert response.status_code == code, response.text
    return response.json()


def get(client, path, code=200):
    response = client.get(API + path)
    assert response.status_code == code, response.text
    return response.json()


def batch_body(name, expiry=None, quantity=55):
    date = expiry or (rules.today() + timedelta(days=80))
    return {
        "name": name,
        "strength": "5 mg",
        "form": "Tablet",
        "unit": "Strip",
        "batch_number": "DEMO-" + name,
        "quantity": quantity,
        "expiry": date.isoformat(),
        "original_expiry": date.isoformat(),
        "expiry_precision": "DAY",
        "storage_declaration": "Synthetic ambient record",
    }


def new_batch(clients, name, *, expiry=None, quantity=55, evidence=True, **overrides):
    body = batch_body(name, expiry, quantity)
    batch = post(clients["donor"], "/medicines", body, 201)
    post(clients["donor"], f"/medicines/{batch['id']}/submit")
    fields = {
        "critical_confirmed": True,
        "package": "INTACT",
        "seal": "VERIFIED",
        "storage": "VERIFIED",
        "source": "VERIFIED",
        "recall": "CLEAR",
        "category": "STANDARD",
        **overrides,
    }
    if evidence:
        post(clients["verifier"], f"/verifications/{batch['id']}/confirm", fields)
    return batch


def new_request(clients, name, quantity=40):
    return post(
        clients["recipient"],
        "/requests",
        {
            "name": name,
            "strength": "5 mg",
            "form": "Tablet",
            "unit": "Strip",
            "due": (rules.today() + timedelta(days=14)).isoformat(),
            "quantity": quantity,
            "utilization_days": 7,
        },
        201,
    )


def plan(admin, request, strategy="MEDISHARE"):
    body = {"request_ids": [request["id"]], "strategy": strategy}
    preview = post(admin, "/allocations/preview", body)
    expected = [[line["batch_id"], line["request_id"], line["quantity"]] for line in preview["items"]]
    return {**body, "expected": expected, "idempotency_key": uuid4().hex}


def test_all_roles_and_auth_boundaries(clients):
    unsigned = TestClient(app)
    get(unsigned, "/medicines", 401)
    for role, client in clients.items():
        user = get(client, "/auth/me")
        assert user["role"] == ("PLATFORM_ADMIN" if role == "admin" else role.upper())
        assert "password_hash" not in user
    donor = clients["donor"]
    assert (
        donor.post(
            API + "/medicines", json=batch_body("Origin"), headers={"Origin": "https://invalid.example"}
        ).status_code
        == 403
    )
    assert (
        donor.post(API + "/medicines", json=batch_body("CSRF"), headers={"X-CSRF-Token": ""}).status_code
        == 403
    )
    post(clients["recipient"], "/medicines", batch_body("Wrong role"), 403)
    post(donor, "/medicines", batch_body("Invalid quantity", quantity=0), 422)
    get(donor, "/audit/events", 403)
    temp = signed_in("admin")
    token = temp.cookies["medishare"]
    post(temp, "/auth/logout")
    temp.cookies.set("medishare", token)
    get(temp, "/auth/me", 401)


def test_organization_isolation_and_verification(clients, runtime):
    donor, admin = clients["donor"], clients["admin"]
    with Session(runtime) as db:
        row = db.scalar(select(Batch).where(Batch.org_id != 1))
        other = row.id
        pending = db.scalar(select(Organization).where(Organization.status == "PENDING")).id
    get(donor, f"/medicines/{other}", 404)
    get(donor, f"/organizations/{pending}", 404)
    post(donor, f"/organizations/{pending}/verify", {"status": "VERIFIED", "notes": "test"}, 403)
    result = post(
        admin,
        f"/organizations/{pending}/verify",
        {"status": "VERIFIED", "notes": "Synthetic organization reviewed."},
    )
    assert result["status"] == "VERIFIED"


def test_manual_inventory_edit_invalidates_review(clients):
    batch = new_batch(clients, "Amend")
    key = batch["id"]
    assert get(clients["donor"], f"/eligibility/{key}")["status"] == "PASS"
    payload = {**batch_body("Amend"), "manufacturer": "Revised fictional source"}
    response = clients["donor"].patch(API + f"/medicines/{key}", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "DRAFT"
    assert get(clients["donor"], f"/eligibility/{key}")["status"] == "UNKNOWN_HOLD"
    history = get(clients["donor"], f"/medicines/{key}/history")
    assert history["items"][0]["kind"] == "INTAKE"


def test_real_ocr_and_evidence(clients):
    donor, verifier = clients["donor"], clients["verifier"]
    bad = donor.post(
        API + "/ocr/extract", files={"file": ("sample.png", b"plain text", "image/png")}, data={"rotate": "0"}
    )
    assert bad.status_code == 415, bad.text
    from app.research import ROOT

    fixture = ROOT / "research" / "fixtures" / "label-01.png"
    response = donor.post(
        API + "/ocr/extract",
        files={"file": ("label.png", fixture.read_bytes(), "image/png")},
        data={"rotate": "0"},
    )
    if response.status_code == 503:
        import pytest

        pytest.skip(response.json()["detail"])
    assert response.status_code == 201, response.text
    ocr_result = response.json()
    assert ocr_result["fields"]["batch"]["value"] == "AT2601"
    assert 0 <= ocr_result["fields"]["batch"]["confidence"] <= 100
    key = ocr_result["id"]
    assert get(verifier, f"/ocr/{key}")["raw"] == ocr_result["raw"]
    get(clients["recipient"], f"/ocr/{key}", 403)
    batch = post(donor, "/medicines", {**batch_body("Scanned"), "extraction_id": key}, 201)
    post(donor, f"/medicines/{batch['id']}/submit")
    decision = post(
        verifier,
        f"/verifications/{batch['id']}/confirm",
        {
            "critical_confirmed": True,
            "corrected": {**batch_body("Corrected"), "extraction_id": key},
            "package": "INTACT",
            "seal": "VERIFIED",
            "storage": "VERIFIED",
            "source": "VERIFIED",
            "recall": "CLEAR",
            "category": "STANDARD",
        },
    )
    assert decision["batch"]["medicine"] == "Corrected"
    assert get(donor, f"/ocr/{key}")["raw"] == ocr_result["raw"]
    assert donor.get(API + f"/ocr/{key}/image").headers["content-type"] == "image/png"


def test_ocr_dependency_error_leaves_manual_entry_usable(clients, monkeypatch):
    monkeypatch.setattr(ocr, "binary", lambda: "missing-example-tesseract")
    buffer = BytesIO()
    Image.new("RGB", (100, 100), "white").save(buffer, "PNG")
    response = clients["donor"].post(
        API + "/ocr/extract", files={"file": ("package.png", buffer.getvalue(), "image/png")}
    )
    assert response.status_code == 503
    assert post(clients["donor"], "/medicines", batch_body("Manual after OCR"), 201)["status"] == "DRAFT"


def test_full_workflow_and_duplicate_transitions(clients):
    admin, donor, verifier, recipient = [
        clients[item] for item in ("admin", "donor", "verifier", "recipient")
    ]
    batch = new_batch(clients, "Lifecycle", quantity=55)
    req = new_request(clients, "Lifecycle", 40)
    for strategy in ("FIFO", "EEFO", "MEDISHARE"):
        assert plan(admin, req, strategy)["expected"] == [[batch["id"], req["id"], 40]]
    body = plan(admin, req)
    assert (
        post(admin, "/allocations/preview", {"request_ids": [req["id"]], "strategy": "FIFO"})["items"][0][
            "quantity"
        ]
        == 40
    )
    result = post(admin, "/allocations/commit", body, 201)
    assert post(admin, "/allocations/commit", body, 201) == result
    key = result["items"][0]["id"]
    post(admin, f"/transfers/{key}/approve", {}, 403)
    post(verifier, f"/transfers/{key}/reserve", {}, 409)
    get(donor, f"/transfers/{key}", 404)
    post(verifier, f"/transfers/{key}/approve", {})
    post(verifier, f"/transfers/{key}/reserve", {})
    assert get(donor, f"/medicines/{batch['id']}")["reserved"] == 40
    post(recipient, f"/transfers/{key}/dispatch", {}, 403)
    post(donor, f"/transfers/{key}/dispatch", {})
    post(donor, f"/transfers/{key}/dispatch", {}, 409)
    post(recipient, f"/transfers/{key}/receive", {})
    post(recipient, f"/transfers/{key}/receive", {}, 409)
    assert get(recipient, f"/requests/{req['id']}")["fulfilled"] == 40
    latest = get(donor, f"/medicines/{batch['id']}")
    assert latest["quantity"] == 15 and latest["reserved"] == 0
    assert get(recipient, f"/transfers/lookup/{result['items'][0]['ref']}")["state"] == "RECEIVED"
    assert recipient.get(API + f"/transfers/{key}/qr").headers["content-type"] == "image/png"
    assert get(recipient, "/notifications")["unread"] > 0
    post(recipient, "/notifications/read-all")
    assert get(recipient, "/notifications")["unread"] == 0
    assert post(admin, "/audit/verify")["valid"]


def test_expired_hold_and_recalled_stock_cannot_allocate(clients):
    for name, expiry, evidence, kwargs in (
        ("Expired case", rules.today() - timedelta(days=2), True, {}),
        ("Unknown case", None, True, {"storage": "UNKNOWN"}),
        ("Recalled case", None, True, {"recall": "RECALLED"}),
        ("Pending case", None, False, {}),
    ):
        stock = new_batch(clients, name, expiry=expiry, evidence=evidence, **kwargs)
        req = new_request(clients, name)
        assert get(clients["admin"], f"/eligibility/{stock['id']}")["status"] in ("FAIL", "UNKNOWN_HOLD")
        proposal = plan(clients["admin"], req)
        assert proposal["expected"] == []
        proposal["expected"] = [[stock["id"], req["id"], req["quantity"]]]
        post(clients["admin"], "/allocations/commit", proposal, 409)


def test_reservation_race_and_release(clients, runtime):
    admin, d, verifier = (clients[k] for k in ("admin", "donor", "verifier"))
    batch = new_batch(clients, "Capacity race", quantity=40)
    requests = [new_request(clients, "Capacity race", 35) for _ in range(2)]
    keys = [post(admin, "/allocations/commit", plan(admin, req), 201)["items"][0]["id"] for req in requests]
    for key in keys:
        post(verifier, f"/transfers/{key}/approve", {})
    gate = Barrier(2)

    def reserve(key):
        caller = signed_in("verifier")
        gate.wait(timeout=10)
        return key, caller.post(API + f"/transfers/{key}/reserve", json={}).status_code

    with ThreadPoolExecutor(2) as pool:
        results = dict(pool.map(reserve, keys))
    assert sorted(results.values()) == [200, 409]
    winner = next(key for key, status in results.items() if status == 200)
    post(d, f"/transfers/{winner}/cancel", {"notes": "Synthetic cancellation."})
    assert get(d, f"/medicines/{batch['id']}")["reserved"] == 0


def test_research_persists_and_exports(clients):
    admin = clients["admin"]
    row = post(admin, "/research/allocation", code=201)
    assert row["dataset_size"] == 20
    result = get(admin, f"/research/experiments/{row['id']}")
    assert result["metrics"]["MEDISHARE"]["eligibility_violations"] == 0
    summary = get(admin, "/dashboard/summary")
    assert summary["allocation_benchmark"]["id"] == row["id"]
    assert summary["allocation_benchmark"]["strategies"] == {
        strategy: metrics["fulfillment_pct"] for strategy, metrics in result["metrics"].items()
    }
    assert get(clients["donor"], "/dashboard/summary")["allocation_benchmark"] is None
    assert get(admin, "/research/experiments?kind=allocation&limit=1")["items"][0]["id"] == row["id"]
    assert (
        admin.get(API + f"/research/experiments/{row['id']}/export?format=csv")
        .headers["content-type"]
        .startswith("text/csv")
    )


def test_dashboard_receipts_match_visible_received_transfers(clients):
    from collections import Counter

    for role in ("admin", "recipient", "donor", "verifier"):
        client = clients[role]
        transfers = get(client, "/transfers?status=RECEIVED")["items"]
        expected = Counter()
        for transfer in transfers:
            expected[transfer["unit"]] += transfer["quantity"]
        summary = get(client, "/dashboard/summary")
        assert summary["metrics"]["completed_transfers"] == len(transfers)
        assert {row["unit"]: row["quantity"] for row in summary["simulated_receipts"]} == expected
        assert all(transfer["state"] == "RECEIVED" for transfer in transfers)


def test_profile_enrichment_is_idempotent_and_leaves_authored_fields(runtime):
    from app.demo_profiles import enrich

    with Session(runtime) as db:
        legacy = db.scalar(select(Organization).where(Organization.registration == "DEMO-ORG-01"))
        authored = db.scalar(select(Organization).where(Organization.registration == "DEMO-ORG-02"))
        for org in (legacy, authored):
            org.city, org.state, org.address = "Fictional demonstration region", "", ""
        authored.address = "Authored address"
        existing_id = legacy.id
        db.commit()
        assert enrich(db) == 1
        assert enrich(db) == 0
        assert db.get(Organization, existing_id).city == "Coimbatore"
        assert authored.address == "Authored address"


def test_dispatch_rechecks_policy_and_preserves_reserved_stock(clients):
    admin, donor, verifier = (clients[key] for key in ("admin", "donor", "verifier"))
    stock = new_batch(clients, "Policy change", quantity=30)
    req = new_request(clients, "Policy change", 12)
    key = post(admin, "/allocations/commit", plan(admin, req), 201)["items"][0]["id"]
    post(verifier, f"/transfers/{key}/approve", {})
    post(verifier, f"/transfers/{key}/reserve", {})
    policy = get(admin, "/policy")
    thresholds = {
        name: policy[name]
        for name in ("min_days", "transit_days", "require_seal", "critical_days", "soon_days", "monitor_days")
    }
    post(admin, "/policy", {**thresholds, "min_days": 100}, 201)
    try:
        post(donor, f"/transfers/{key}/dispatch", {}, 409)
        batch = get(donor, f"/medicines/{stock['id']}")
        assert batch["quantity"] == 30 and batch["reserved"] == 12
        assert get(donor, f"/transfers/{key}")["state"] == "RESERVED"
    finally:
        post(admin, "/policy", thresholds, 201)


def test_upload_request_limit_is_enforced(clients):
    donor = clients["donor"]
    oversized = b"0" * (9 * 1024 * 1024 + 1)
    response = donor.post(API + "/ocr/extract", files={"file": ("oversized.png", oversized, "image/png")})
    assert response.status_code == 413

    def upload_stream():
        for _ in range(10):
            yield b"0" * (1024 * 1024)

    response = donor.post(
        API + "/medicines", content=upload_stream(), headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
