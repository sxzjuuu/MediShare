from collections import Counter

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select, update

from . import audit, rules
from .db import record, serialize_writes
from .models import (
    Allocation,
    Audit,
    Batch,
    Experiment,
    Medicine,
    Notification,
    Organization,
    OrgReview,
    Policy,
    Request,
    ResearchResult,
    Role,
    Transfer,
    User,
)
from .schemas import OrgInput, OrgStatusInput, PolicyInput, UserInput, UserStatus
from .security import STAFF, Actor, Db, hasher, own, public_user, require
from .views import Paging, batch_query, batch_view, csv_response, find, page, scope, transfer_scope

router = APIRouter()


@router.get("/organizations")
def organizations(actor: Actor, db: Db, paging: Paging):
    query = scope(select(Organization), Organization.id, actor)
    if paging.q:
        query = query.where(
            or_(
                Organization.name.icontains(paging.q, autoescape=True),
                Organization.registration.icontains(paging.q, autoescape=True),
            )
        )
    if paging.status:
        query = query.where(Organization.status == paging.status)
    return page(db, query.order_by(Organization.name), paging)


def check_org_unique(db, body, skip=0):
    if db.scalar(
        select(Organization.id).where(
            Organization.id != skip,
            or_(Organization.name == body.name, Organization.registration == body.registration),
        )
    ):
        raise HTTPException(409, "The organization name or registration identifier already exists.")


@router.post("/organizations", status_code=201)
def create_org(body: OrgInput, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    serialize_writes(db)
    check_org_unique(db, body)
    row = Organization(**body.model_dump())
    db.add(row)
    db.flush()
    audit.append(
        db, actor, "ORGANIZATION_REGISTERED", "organization", row.id, {"registration": row.registration}
    )
    db.commit()
    return record(row)


@router.get("/organizations/{key}")
def organization(key: int, actor: Actor, db: Db):
    own(actor, key, *STAFF)
    row = find(db, Organization, key)
    return {
        **record(row),
        "reviews": [
            record(review)
            for review in db.scalars(
                select(OrgReview).where(OrgReview.org_id == key).order_by(OrgReview.id.desc())
            )
        ],
    }


@router.patch("/organizations/{key}")
def edit_org(key: int, body: OrgInput, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    serialize_writes(db)
    check_org_unique(db, body, key)
    row = find(db, Organization, key)
    before = record(row)
    for field, value in body.model_dump().items():
        setattr(row, field, value)
    if row.kind != before["kind"] or row.registration != before["registration"]:
        row.status = "PENDING"
    audit.append(
        db, actor, "ORGANIZATION_AMENDED", "organization", key, {"before": before, "after": record(row)}
    )
    db.commit()
    return record(row)


@router.post("/organizations/{key}/verify")
def verify_org(key: int, body: OrgStatusInput, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    serialize_writes(db)
    row = find(db, Organization, key)
    if not body.notes:
        raise HTTPException(422, "Record the reason for the administrative decision.")
    old, row.status = row.status, body.status
    db.add(OrgReview(org_id=key, actor_id=actor.id, status=body.status, notes=body.notes))
    audit.append(
        db,
        actor,
        "ORGANIZATION_REVIEWED",
        "organization",
        key,
        {"from": old, "to": body.status, "notes": body.notes},
    )
    db.commit()
    return record(row)


@router.get("/users")
def users(actor: Actor, db: Db, paging: Paging):
    require(actor, Role.ADMIN)
    query = select(User)
    if paging.q:
        query = query.where(
            or_(
                User.email.icontains(paging.q, autoescape=True),
                User.name.icontains(paging.q, autoescape=True),
            )
        )
    return page(db, query.order_by(User.id.desc()), paging, lambda user: public_user(user, db))


@router.post("/users", status_code=201)
def create_user(body: UserInput, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    password_hash = hasher.hash(body.password)
    serialize_writes(db)
    if body.role in (Role.RECIPIENT, Role.DONOR):
        find(db, Organization, body.org_id)
    elif body.org_id is not None:
        raise HTTPException(422, "Staff accounts must be independent of member organizations.")
    if db.scalar(select(User.id).where(User.email == body.email.casefold())):
        raise HTTPException(409, "An account already uses this email.")
    row = User(
        email=body.email.casefold(),
        name=body.name,
        role=body.role,
        org_id=body.org_id,
        password_hash=password_hash,
    )
    db.add(row)
    db.flush()
    audit.append(db, actor, "USER_CREATED", "user", row.id, {"role": row.role, "organization": row.org_id})
    db.commit()
    return public_user(row, db)


@router.patch("/users/{key}")
def user_status(key: int, body: UserStatus, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    serialize_writes(db)
    if key == actor.id:
        raise HTTPException(409, "You cannot change your own account status.")
    row = find(db, User, key)
    row.active = body.active
    if not body.active:
        from sqlalchemy import delete

        from .models import LoginSession

        db.execute(delete(LoginSession).where(LoginSession.user_id == key))
    audit.append(db, actor, "USER_STATUS_CHANGED", "user", key, {"active": row.active})
    db.commit()
    return public_user(row, db)


@router.get("/policy")
def read_policy(actor: Actor, db: Db):
    return record(rules.policy(db))


@router.post("/policy", status_code=201)
def policy_update(body: PolicyInput, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    serialize_writes(db)
    row = Policy(**body.model_dump())
    db.add(row)
    db.flush()
    audit.append(db, actor, "POLICY_CHANGED", "policy", row.id, record(row))
    db.commit()
    return record(row)


@router.get("/audit/events")
def audit_events(actor: Actor, db: Db, paging: Paging):
    require(actor, Role.ADMIN)
    query = select(Audit)
    if paging.q:
        query = query.where(
            or_(
                Audit.event.icontains(paging.q, autoescape=True),
                Audit.entity.icontains(paging.q, autoescape=True),
            )
        )
    if paging.status:
        query = query.where(Audit.entity == paging.status)
    return page(db, query.order_by(Audit.id.desc()), paging)


@router.get("/audit/events/{key}")
def audit_event(key: int, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    return record(find(db, Audit, key))


@router.get("/audit/export")
def audit_export(actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    rows = (
        {**record(row), "payload": audit.canonical(row.payload)}
        for row in db.scalars(select(Audit).order_by(Audit.id))
    )
    return csv_response(
        "medishare-audit",
        rows,
        (
            "id",
            "timestamp",
            "event",
            "entity",
            "entity_id",
            "actor_id",
            "role",
            "org_id",
            "payload",
            "previous",
            "digest",
            "schema_version",
        ),
    )


@router.post("/audit/verify")
def verify(actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    return audit.ledger(db)


@router.get("/notifications")
def notifications(actor: Actor, db: Db, paging: Paging):
    query = select(Notification).where(Notification.user_id == actor.id)
    unread = db.scalar(select(func.count()).select_from(query.where(~Notification.read).subquery()))
    return {**page(db, query.order_by(Notification.id.desc()), paging), "unread": unread}


@router.post("/notifications/read-all")
def read_all(actor: Actor, db: Db):
    db.execute(
        update(Notification).where(Notification.user_id == actor.id, ~Notification.read).values(read=True)
    )
    db.commit()
    return {"read": True}


@router.post("/notifications/{key}/read")
def mark_read(key: int, actor: Actor, db: Db):
    row = find(db, Notification, key)
    if row.user_id != actor.id:
        raise HTTPException(404, "Notification not found.")
    row.read = True
    db.commit()
    return record(row)


@router.get("/dashboard/summary")
def dashboard(actor: Actor, db: Db):
    config, current = rules.policy(db), rules.today()
    query = batch_query(actor).where(~Batch.archived)
    batches = (
        [batch_view(*row, config, current) for row in db.execute(query)]
        if actor.role != Role.RECIPIENT
        else []
    )
    transfers = list(db.scalars(transfer_scope(select(Transfer), actor)))
    reqs = list(db.scalars(scope(select(Request), Request.org_id, actor))) if actor.role != Role.DONOR else []
    open_requests = [
        item for item in reqs if item.status in ("OPEN", "PARTIALLY_FULFILLED") and item.due >= current
    ]
    upcoming = sorted(
        (b for b in batches if b["expiry_status"] in {"CRITICAL", "EXPIRING_SOON", "MONITOR"}),
        key=lambda b: b["days_remaining"],
    )
    metrics = {
        "batches": len(batches),
        "available": sum(row["free"] for row in batches),
        "eligible": sum(row["free"] for row in batches if row["eligibility"] == "PASS"),
        "expiring": sum(row["expiry_status"] in ("CRITICAL", "EXPIRING_SOON") for row in batches),
        "expired": sum(row["expiry_status"] == "EXPIRED" for row in batches),
        "pending_verification": sum(row["status"] == "PENDING" for row in batches),
        "open_requests": len(open_requests),
        "pending_approvals": sum(row.state == "PENDING_APPROVAL" for row in transfers),
        "active_transfers": sum(row.state in ("APPROVED", "RESERVED", "DISPATCHED") for row in transfers),
        "completed_transfers": sum(row.state == "RECEIVED" for row in transfers),
    }
    expiry = Counter(row["expiry_status"] for row in batches)
    states = Counter(row["eligibility"] for row in batches)
    activity = Counter(row.received_at[:10] for row in transfers if row.received_at)
    receipt_query = (
        select(Medicine.unit, func.sum(Allocation.quantity))
        .select_from(Transfer)
        .join(Allocation, Transfer.allocation_id == Allocation.id)
        .join(Batch, Allocation.batch_id == Batch.id)
        .join(Medicine, Batch.medicine_id == Medicine.id)
        .where(Transfer.state == "RECEIVED")
        .group_by(Medicine.unit)
        .order_by(Medicine.unit)
    )
    receipts = [
        {"unit": unit, "quantity": quantity}
        for unit, quantity in db.execute(transfer_scope(receipt_query, actor))
    ]
    benchmark = None
    if actor.role == Role.ADMIN:
        latest = db.execute(
            select(Experiment, ResearchResult)
            .join(ResearchResult, ResearchResult.experiment_id == Experiment.id)
            .where(Experiment.kind == "allocation")
            .order_by(Experiment.id.desc())
            .limit(1)
        ).first()
        if latest:
            experiment, result = latest
            benchmark = {
                "id": experiment.id,
                "dataset_size": experiment.dataset_size,
                "strategies": {
                    name: value["fulfillment_pct"]
                    for name, value in result.metrics.items()
                    if "fulfillment_pct" in value
                },
            }
    return {
        "metrics": metrics,
        "expiry": expiry,
        "eligibility": states,
        "upcoming": upcoming[:6],
        "fulfillment": {
            "requested": sum(row.quantity for row in reqs),
            "received": sum(row.fulfilled for row in reqs),
        },
        "activity": [{"date": day, "received": activity[day]} for day in sorted(activity)[-14:]],
        "simulated_receipts": receipts,
        "allocation_benchmark": benchmark,
        "as_of": current,
    }
