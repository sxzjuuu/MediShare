import hashlib
from io import BytesIO
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from sqlalchemy import or_, select

from . import audit, ocr, rules
from .allocation import ACTIVE, move
from .db import STORAGE, record, serialize_writes
from .models import (
    Allocation,
    Batch,
    Evaluation,
    Extraction,
    Image,
    Medicine,
    Movement,
    OCRField,
    Organization,
    Review,
    Role,
    RuleResult,
    Transfer,
)
from .schemas import BatchInput, BatchReview
from .security import STAFF, Actor, Db, active_org, own, require
from .views import Paging, batch_query, batch_view, csv_response, expiry_status, extraction_view, find, page

router = APIRouter()


def catalog(db, body):
    identity, strength, form, unit = (
        " ".join(getattr(body, field).split()).casefold() for field in ("name", "strength", "form", "unit")
    )
    row = db.scalar(
        select(Medicine).where(
            Medicine.identity == identity,
            Medicine.strength == strength,
            Medicine.form == form,
            Medicine.unit == unit,
        )
    )
    if row is None:
        row = Medicine(name=body.name, identity=identity, strength=strength, form=form, unit=unit)
        db.add(row)
        db.flush()
    return row.id


def visible_batch(db, key, actor):
    require(actor, Role.DONOR, *STAFF)
    row = find(db, Batch, key)
    own(actor, row.org_id, *STAFF)
    return row


def details(db, batch):
    return batch_view(
        batch,
        db.get(Medicine, batch.medicine_id),
        db.get(Organization, batch.org_id),
        rules.policy(db),
        rules.today(),
    )


def payload(body):
    return body.model_dump(exclude={"name", "strength", "form", "unit", "quantity"})


def expiry_valid(body):
    if body.manufactured and body.expiry and body.manufactured > body.expiry:
        raise HTTPException(422, "Manufacturing date must precede or equal expiry.")
    if body.expiry and body.expiry_precision == "MONTH":
        from calendar import monthrange

        if body.expiry.day != monthrange(body.expiry.year, body.expiry.month)[1]:
            raise HTTPException(422, "A month-only expiry must use the last day of the printed month.")


def inventory_query(actor, paging):
    query = batch_query(actor).where(~Batch.archived)
    if paging.q:
        query = query.where(
            or_(
                Medicine.name.icontains(paging.q, autoescape=True),
                Batch.batch_number.icontains(paging.q, autoescape=True),
            )
        )
    if paging.status:
        query = query.where(Batch.status == paging.status)
    order = {
        "expiry": Batch.expiry.asc().nulls_last(),
        "quantity": Batch.quantity.desc(),
        "medicine": Medicine.identity,
    }.get(paging.sort, Batch.id.desc())
    return query.order_by(order, Batch.id)


@router.get("/medicines")
def inventory(actor: Actor, db: Db, paging: Paging):
    require(actor, Role.DONOR, *STAFF)
    config, current = rules.policy(db), rules.today()
    return page(db, inventory_query(actor, paging), paging, lambda *row: batch_view(*row, config, current))


@router.get("/medicines/export")
def inventory_export(actor: Actor, db: Db, paging: Paging):
    require(actor, Role.DONOR, *STAFF)
    config, current = rules.policy(db), rules.today()
    rows = (batch_view(*row, config, current) for row in db.execute(inventory_query(actor, paging)))
    return csv_response(
        "medishare-inventory",
        rows,
        (
            "id",
            "medicine",
            "batch_number",
            "organization",
            "expiry",
            "quantity",
            "reserved",
            "eligibility",
            "expiry_status",
        ),
    )


@router.post("/medicines", status_code=201)
def create_batch(body: BatchInput, actor: Actor, db: Db):
    require(actor, Role.DONOR)
    serialize_writes(db)
    active_org(db, actor)
    expiry_valid(body)
    if body.extraction_id is not None:
        extraction_view(db, body.extraction_id, actor)
        if db.scalar(select(Batch.id).where(Batch.extraction_id == body.extraction_id)):
            raise HTTPException(409, "This OCR extraction is already attached to a batch.")
    batch = Batch(
        org_id=actor.org_id,
        created_by=actor.id,
        medicine_id=catalog(db, body),
        quantity=body.quantity,
        **payload(body),
    )
    db.add(batch)
    db.flush()
    db.add(
        Movement(
            batch_id=batch.id,
            actor_id=actor.id,
            quantity_delta=batch.quantity,
            reserved_delta=0,
            kind="INTAKE",
        )
    )
    audit.append(db, actor, "MEDICINE_CREATED", "batch", batch.id, {"batch_number": batch.batch_number})
    db.commit()
    return details(db, batch)


@router.get("/medicines/{key}")
def read_batch(key: int, actor: Actor, db: Db):
    batch = visible_batch(db, key, actor)
    reviews = db.scalars(select(Review).where(Review.batch_id == key).order_by(Review.id.desc()))
    return {**details(db, batch), "reviews": [record(review) for review in reviews]}


@router.patch("/medicines/{key}")
def edit_batch(key: int, body: BatchInput, actor: Actor, db: Db):
    require(actor, Role.DONOR)
    serialize_writes(db)
    active_org(db, actor)
    batch = visible_batch(db, key, actor)
    if batch.archived or batch.reserved:
        raise HTTPException(409, "Archived batches and batches with reservations cannot be amended.")
    if db.scalar(
        select(Transfer.id)
        .join(Allocation)
        .where(Allocation.batch_id == key, Transfer.state.in_(ACTIVE))
        .limit(1)
    ):
        raise HTTPException(409, "Cancel or resolve outstanding transfers before amending this batch.")
    expiry_valid(body)
    if body.extraction_id != batch.extraction_id:
        raise HTTPException(422, "Original OCR evidence cannot be replaced.")
    before = details(db, batch)
    values = payload(body)
    medicine_id = catalog(db, body)
    material_change = medicine_id != batch.medicine_id or any(
        getattr(batch, field) != value for field, value in values.items()
    )
    for field, value in values.items():
        setattr(batch, field, value)
    batch.medicine_id = medicine_id
    if material_change:
        batch.status = "DRAFT"
        for field in ("package", "seal", "source", "storage", "recall", "category"):
            setattr(batch, field, "UNKNOWN")
    if body.quantity != batch.quantity:
        move(db, actor, batch, "ADJUSTMENT", quantity=body.quantity - batch.quantity)
    audit.append(db, actor, "MEDICINE_AMENDED", "batch", key, {"before": before, "after": details(db, batch)})
    db.commit()
    return details(db, batch)


@router.post("/medicines/{key}/archive")
def archive(key: int, actor: Actor, db: Db):
    require(actor, Role.DONOR)
    serialize_writes(db)
    batch = visible_batch(db, key, actor)
    active_org(db, actor)
    if batch.archived:
        raise HTTPException(409, "Batch is already archived.")
    if db.scalar(
        select(Transfer.id)
        .join(Allocation)
        .where(Allocation.batch_id == key, Transfer.state.in_(ACTIVE))
        .limit(1)
    ):
        raise HTTPException(409, "Resolve outstanding transfers before archiving.")
    batch.archived = True
    audit.append(db, actor, "MEDICINE_ARCHIVED", "batch", key)
    db.commit()
    return details(db, batch)


@router.get("/medicines/{key}/history")
def movements(key: int, actor: Actor, db: Db, paging: Paging):
    visible_batch(db, key, actor)
    return page(db, select(Movement).where(Movement.batch_id == key).order_by(Movement.id.desc()), paging)


@router.post("/medicines/{key}/submit")
def submit(key: int, actor: Actor, db: Db):
    require(actor, Role.DONOR)
    serialize_writes(db)
    active_org(db, actor)
    batch = visible_batch(db, key, actor)
    if batch.archived or batch.status not in ("DRAFT", "CLARIFICATION", "EVIDENCE_REQUIRED", "REJECTED"):
        raise HTTPException(409, "The batch cannot be submitted in its current state.")
    batch.status = "PENDING"
    event = audit.append(db, actor, "VERIFICATION_REQUESTED", "batch", key)
    audit.notify(
        db,
        f"review:{event.id}",
        f"Batch {batch.batch_number} needs verification.",
        f"/verification/{key}",
        roles=(Role.VERIFIER,),
    )
    db.commit()
    return details(db, batch)


@router.get("/verifications/pending")
def review_queue(actor: Actor, db: Db, paging: Paging):
    require(actor, *STAFF)
    config, current = rules.policy(db), rules.today()
    query = batch_query(actor).where(Batch.status == "PENDING", ~Batch.archived).order_by(Batch.id.desc())
    return page(db, query, paging, lambda *row: batch_view(*row, config, current))


@router.post("/verifications/{key}/{action}")
def review_batch(
    key: int,
    action: Literal["confirm", "reject", "clarification", "evidence"],
    body: BatchReview,
    actor: Actor,
    db: Db,
):
    require(actor, Role.VERIFIER)
    serialize_writes(db)
    batch = visible_batch(db, key, actor)
    if batch.created_by == actor.id:
        raise HTTPException(403, "An independent reviewer is required.")
    if batch.status != "PENDING" or batch.archived:
        raise HTTPException(409, "This batch is not awaiting review.")
    original = jsonable_encoder(details(db, batch))
    if action == "confirm":
        if body.corrected:
            expiry_valid(body.corrected)
            if (
                body.corrected.extraction_id != batch.extraction_id
                or body.corrected.quantity != batch.quantity
            ):
                raise HTTPException(422, "Quantity and original OCR evidence cannot be changed in review.")
            for field, value in payload(body.corrected).items():
                setattr(batch, field, value)
            batch.medicine_id = catalog(db, body.corrected)
        if (
            not body.critical_confirmed
            or not batch.expiry
            or batch.expiry_precision == "UNKNOWN"
            or not batch.original_expiry
        ):
            raise HTTPException(
                422,
                "Confirm critical fields, record printed expiry and enter a normalized date with precision.",
            )
        for field in ("package", "seal", "source", "storage", "recall", "category"):
            setattr(batch, field, getattr(body, field))
        batch.status = "VERIFIED"
    else:
        if not body.notes:
            raise HTTPException(422, "Explain the review decision.")
        batch.status = {
            "reject": "REJECTED",
            "clarification": "CLARIFICATION",
            "evidence": "EVIDENCE_REQUIRED",
        }[action]
    corrected = jsonable_encoder(details(db, batch))
    db.add(
        Review(
            batch_id=key,
            actor_id=actor.id,
            notes=body.notes,
            status=batch.status,
            original=original,
            corrected=corrected,
        )
    )
    event = audit.append(
        db,
        actor,
        "BATCH_REVIEWED",
        "batch",
        key,
        {"decision": batch.status, "before": original, "after": corrected, "notes": body.notes},
    )
    result = rules.persist(db, batch, actor)
    audit.notify(
        db,
        f"reviewed:{event.id}",
        f"Batch {batch.batch_number} review: {batch.status.lower()}.",
        f"/inventory/{key}",
        orgs=(batch.org_id,),
    )
    db.commit()
    return {"batch": corrected, "evaluation": result}


@router.get("/eligibility/{key}")
def eligibility(key: int, actor: Actor, db: Db):
    batch = visible_batch(db, key, actor)
    history = db.scalars(
        select(Evaluation).where(Evaluation.batch_id == key).order_by(Evaluation.id.desc()).limit(50)
    ).all()
    return {
        **rules.for_batch(db, batch),
        "history": [
            {
                **record(row),
                "rules": [
                    record(rule)
                    for rule in db.scalars(select(RuleResult).where(RuleResult.evaluation_id == row.id))
                ],
            }
            for row in history
        ],
    }


@router.post("/eligibility/evaluate/{key}")
def evaluate(key: int, actor: Actor, db: Db):
    require(actor, *STAFF)
    serialize_writes(db)
    batch = visible_batch(db, key, actor)
    response = rules.persist(db, batch, actor)
    db.commit()
    return response


@router.get("/expiry/summary")
def expiry_summary(actor: Actor, db: Db):
    require(actor, Role.DONOR, *STAFF)
    config, current = rules.policy(db), rules.today()
    counts = dict.fromkeys(("EXPIRED", "CRITICAL", "EXPIRING_SOON", "MONITOR", "HEALTHY", "UNKNOWN"), 0)
    for batch, _, _ in db.execute(batch_query(actor).where(~Batch.archived)):
        counts[expiry_status(batch, config, current)[0]] += 1
    return {"as_of": current, "counts": counts, "policy": record(config)}


@router.get("/expiry/upcoming")
def upcoming(actor: Actor, db: Db, paging: Paging):
    require(actor, Role.DONOR, *STAFF)
    config, current = rules.policy(db), rules.today()
    query = batch_query(actor).where(~Batch.archived)
    if paging.status == "UNKNOWN":
        query = query.where(
            or_(Batch.expiry.is_(None), Batch.status != "VERIFIED", Batch.expiry_precision == "UNKNOWN")
        )
    elif paging.status:
        from datetime import timedelta

        limits = {
            "EXPIRED": (None, -1),
            "CRITICAL": (0, config.critical_days),
            "EXPIRING_SOON": (config.critical_days + 1, config.soon_days),
            "MONITOR": (config.soon_days + 1, config.monitor_days),
            "HEALTHY": (config.monitor_days + 1, None),
        }
        if paging.status not in limits:
            raise HTTPException(422, "Unknown expiry status.")
        lower, upper = limits[paging.status]
        query = query.where(
            Batch.expiry.is_not(None), Batch.status == "VERIFIED", Batch.expiry_precision != "UNKNOWN"
        )
        if lower is not None:
            query = query.where(Batch.expiry >= current + timedelta(days=lower))
        if upper is not None:
            query = query.where(Batch.expiry <= current + timedelta(days=upper))
    return page(
        db,
        query.order_by(Batch.expiry.asc().nulls_last(), Batch.id),
        paging,
        lambda *row: batch_view(*row, config, current),
    )


@router.post("/expiry/refresh")
def expiry_refresh(actor: Actor, db: Db):
    require(actor, Role.DONOR, *STAFF)
    serialize_writes(db)
    config, current = rules.policy(db), rules.today()
    for batch, _, _ in db.execute(batch_query(actor).where(~Batch.archived)):
        status, remaining = expiry_status(batch, config, current)
        if status in {"EXPIRED", "CRITICAL", "EXPIRING_SOON"}:
            audit.notify(
                db,
                f"expiry:{batch.id}:{batch.expiry}:{status}",
                f"Batch {batch.batch_number}: {status.lower().replace('_', ' ')} ({remaining} days).",
                f"/inventory/{batch.id}",
                orgs=(batch.org_id,),
            )
    db.commit()
    return expiry_summary(actor, db)


@router.post("/ocr/extract", status_code=201)
def extract(
    file: UploadFile, actor: Actor, db: Db, rotate: Annotated[Literal["0", "90", "180", "270"], Form()] = "0"
):
    require(actor, Role.DONOR)
    active_org(db, actor)
    contents = file.file.read(ocr.MAX_BYTES + 1)
    original = ocr.decode(contents)
    angle = int(rotate)
    found = ocr.scan(original.rotate(-angle, expand=True) if angle else original)
    # Preserve the input bytes under a generated name. Validate MIME again on read.
    directory = STORAGE / "uploads"
    directory.mkdir(parents=True, exist_ok=True)
    name = uuid4().hex
    target = directory / name
    serialize_writes(db)
    active_org(db, actor)
    try:
        target.write_bytes(contents)
        image = Image(org_id=actor.org_id, filename=name, sha256=hashlib.sha256(contents).hexdigest())
        db.add(image)
        db.flush()
        extraction = Extraction(image_id=image.id, raw=found["raw"], milliseconds=found["milliseconds"])
        db.add(extraction)
        db.flush()
        db.add_all(
            [
                OCRField(extraction_id=extraction.id, field=field, value=value)
                for field, value in found["fields"].items()
            ]
        )
        audit.append(db, actor, "OCR_EXTRACTED", "extraction", extraction.id, {"image_sha256": image.sha256})
        db.commit()
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {"id": extraction.id, **found}


@router.get("/ocr/{key}")
def read_extraction(key: int, actor: Actor, db: Db):
    require(actor, Role.DONOR, *STAFF)
    return extraction_view(db, key, actor)[0]


@router.get("/ocr/{key}/image")
def image_view(key: int, actor: Actor, db: Db):
    from fastapi.responses import Response

    require(actor, Role.DONOR, *STAFF)
    _, image = extraction_view(db, key, actor)
    if Path(image.filename).name != image.filename:
        raise HTTPException(404, "Image not found.")
    path = STORAGE / "uploads" / image.filename
    if not path.is_file():
        raise HTTPException(404, "Image not found.")
    contents = path.read_bytes()
    if hashlib.sha256(contents).hexdigest() != image.sha256:
        raise HTTPException(409, "The original image failed integrity verification.")
    normalized = ocr.decode(contents)
    with BytesIO() as buffer:
        normalized.save(buffer, "PNG")
        return Response(
            buffer.getvalue(), media_type="image/png", headers={"Cache-Control": "private, no-store"}
        )
