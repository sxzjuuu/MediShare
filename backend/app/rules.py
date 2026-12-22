from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select

from .audit import append
from .models import Evaluation, Organization, Policy, RuleResult

PASS, FAIL, HOLD = "PASS", "FAIL", "UNKNOWN_HOLD"


def today():
    return datetime.now(UTC).date()


def policy(db):
    return db.scalar(select(Policy).order_by(Policy.id.desc()).limit(1))


def status_for(value, expected, failed):
    return PASS if value == expected else FAIL if value == failed else HOLD


def band(expiry, confirmed, current, config):
    if not expiry or not confirmed:
        return "UNKNOWN", None
    days = (expiry - current).days
    for upper, label in (
        (-1, "EXPIRED"),
        (config.critical_days, "CRITICAL"),
        (config.soon_days, "EXPIRING_SOON"),
        (config.monitor_days, "MONITOR"),
    ):
        if days <= upper:
            return label, days
    return "HEALTHY", days


def evaluate(batch, donor, config, current):
    days = (batch.expiry - current).days if batch.expiry else None
    confirmed = batch.status == "VERIFIED"
    checks = [
        (
            "critical_fields",
            PASS if confirmed else FAIL if batch.status == "REJECTED" else HOLD,
            "Independent reviewer confirmed identity, batch and critical fields.",
        ),
        (
            "expiry_confirmed",
            PASS if confirmed and days is not None and batch.expiry_precision != "UNKNOWN" else HOLD,
            "A reviewer confirmed the normalized expiry date and its precision.",
        ),
        (
            "date_order",
            FAIL if batch.manufactured and batch.expiry and batch.manufactured > batch.expiry else PASS,
            "When available, manufacturing date precedes or equals expiry.",
        ),
        (
            "not_expired",
            HOLD if days is None else FAIL if days < 0 else PASS,
            "Printed expiry is on or after today (UTC).",
        ),
        (
            "shelf_life",
            HOLD if days is None else PASS if days >= config.min_days else FAIL,
            f"At least {config.min_days} days remain under prototype policy.",
        ),
        (
            "package",
            status_for(batch.package, "INTACT", "DAMAGED"),
            "The package condition was reviewed as intact.",
        ),
        (
            "seal",
            status_for(batch.seal, "VERIFIED", "FAILED")
            if config.require_seal
            else FAIL
            if batch.seal == "FAILED"
            else PASS,
            "Seal evidence meets the current policy and no seal failure was reported.",
        ),
        ("source", status_for(batch.source, "VERIFIED", "FAILED"), "The reviewer confirmed source evidence."),
        (
            "storage",
            status_for(batch.storage, "VERIFIED", "FAILED"),
            "The reviewer confirmed storage evidence.",
        ),
        (
            "recall",
            status_for(batch.recall, "CLEAR", "RECALLED"),
            "The reviewer recorded a clear recall status.",
        ),
        (
            "category",
            status_for(batch.category, "STANDARD", "PROHIBITED"),
            "The category is permitted by prototype policy.",
        ),
        (
            "donor",
            PASS if donor == "VERIFIED" else FAIL if donor in {"SUSPENDED", "REJECTED"} else HOLD,
            "The donor organization is verified.",
        ),
        ("active_stock", FAIL if batch.archived else PASS, "The batch is active."),
    ]
    overall = (
        FAIL
        if any(state == FAIL for _, state, _ in checks)
        else HOLD
        if any(state == HOLD for _, state, _ in checks)
        else PASS
    )
    return {
        "status": overall,
        "policy_id": config.id,
        "as_of": current,
        "rules": [{"rule": rule, "status": state, "explanation": reason} for rule, state, reason in checks],
        "missing": [rule for rule, state, _ in checks if state == HOLD],
    }


def for_batch(db, batch, current=None, config=None):
    return evaluate(
        batch, db.get(Organization, batch.org_id).status, config or policy(db), current or today()
    )


def persist(db, batch, actor):
    result = for_batch(db, batch)
    row = Evaluation(batch_id=batch.id, status=result["status"], policy_id=result["policy_id"])
    db.add(row)
    db.flush()
    db.add_all([RuleResult(evaluation_id=row.id, **rule) for rule in result["rules"]])
    append(db, actor, "ELIGIBILITY_EVALUATED", "batch", batch.id, {"evaluation": row.id, **result})
    return {"id": row.id, "timestamp": row.created_at, **result}


def fixture(current):
    return SimpleNamespace(
        expiry=current + timedelta(days=45),
        manufactured=None,
        expiry_precision="DAY",
        status="VERIFIED",
        package="INTACT",
        seal="VERIFIED",
        source="VERIFIED",
        storage="VERIFIED",
        recall="CLEAR",
        category="STANDARD",
        archived=False,
    )
