import io

import qrcode
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from sqlalchemy import or_, select

from . import allocation, audit, rules
from .db import record, serialize_writes
from .inventory_api import catalog
from .models import Allocation, CommitReceipt, Medicine, Organization, Request, Role, Transfer
from .schemas import CommitInput, Note, PlanInput, RequestInput
from .security import STAFF, Actor, Db, active_org, require
from .views import (
    Paging,
    accessible_transfer,
    one_request,
    page,
    request_view,
    scope,
    transfer_scope,
    transfer_view,
)

router = APIRouter()


def new_fields(db, body):
    if body.due < rules.today():
        raise HTTPException(422, "Required-by date must be today or later.")
    return {"medicine_id": catalog(db, body), **body.model_dump(exclude={"name", "strength", "form", "unit"})}


@router.get("/requests")
def requests(actor: Actor, db: Db, paging: Paging):
    require(actor, Role.RECIPIENT, *STAFF)
    query = scope(
        select(Request, Medicine, Organization).join(Medicine).join(Organization), Request.org_id, actor
    )
    if paging.q:
        query = query.where(Medicine.name.icontains(paging.q, autoescape=True))
    if paging.status == "EXPIRED":
        query = query.where(Request.due < rules.today(), Request.status.in_(("OPEN", "PARTIALLY_FULFILLED")))
    elif paging.status:
        query = query.where(Request.status == paging.status)
        if paging.status in ("OPEN", "PARTIALLY_FULFILLED"):
            query = query.where(Request.due >= rules.today())
    return page(db, query.order_by(Request.id.desc()), paging, request_view)


@router.post("/requests", status_code=201)
def create_request(body: RequestInput, actor: Actor, db: Db):
    require(actor, Role.RECIPIENT)
    serialize_writes(db)
    active_org(db, actor)
    row = Request(org_id=actor.org_id, **new_fields(db, body))
    db.add(row)
    db.flush()
    audit.append(db, actor, "REQUEST_CREATED", "request", row.id, {"quantity": row.quantity})
    audit.notify(
        db,
        f"new-request:{row.id}",
        f"Request #{row.id} is available for matching.",
        f"/requests/{row.id}",
        roles=(Role.ADMIN, Role.VERIFIER),
    )
    db.commit()
    return request_view(row, db.get(Medicine, row.medicine_id), db.get(Organization, row.org_id))


@router.get("/requests/{key}")
def request_detail(key: int, actor: Actor, db: Db):
    require(actor, Role.RECIPIENT, *STAFF)
    row = one_request(db, actor, key)
    query = transfer_scope(select(Transfer).join(Allocation).where(Allocation.request_id == key), actor)
    view = request_view(row, db.get(Medicine, row.medicine_id), db.get(Organization, row.org_id))
    return {
        **view,
        "allocations": [transfer_view(db, item) for item in db.scalars(query.order_by(Transfer.id.desc()))],
    }


def editable_request(db, actor, key):
    require(actor, Role.RECIPIENT)
    serialize_writes(db)
    active_org(db, actor)
    row = one_request(db, actor, key)
    if row.status != "OPEN" or row.due < rules.today() or row.fulfilled or allocation.demand_held(db, key):
        raise HTTPException(409, "This request is expired, allocated or closed.")
    return row


@router.patch("/requests/{key}")
def edit_request(key: int, body: RequestInput, actor: Actor, db: Db):
    row = editable_request(db, actor, key)
    before = record(row)
    for field, value in new_fields(db, body).items():
        setattr(row, field, value)
    audit.append(db, actor, "REQUEST_AMENDED", "request", key, {"before": before, "after": record(row)})
    db.commit()
    return request_view(row, db.get(Medicine, row.medicine_id), db.get(Organization, row.org_id))


@router.post("/requests/{key}/cancel")
def cancel_request(key: int, actor: Actor, db: Db):
    row = editable_request(db, actor, key)
    row.status = "CANCELLED"
    audit.append(db, actor, "REQUEST_CANCELLED", "request", key)
    db.commit()
    return record(row)


@router.post("/allocations/preview")
def preview(body: PlanInput, actor: Actor, db: Db):
    require(actor, *STAFF)
    return {"strategy": body.strategy, "items": allocation.preview(db, body.strategy, body.request_ids)}


@router.post("/allocations/commit", status_code=201)
def commit(body: CommitInput, actor: Actor, db: Db):
    require(actor, Role.ADMIN)
    serialize_writes(db)
    input_hash = audit.digest(
        {
            "strategy": body.strategy,
            "requests": sorted(set(body.request_ids)),
            "expected": sorted(body.expected),
        }
    )
    prior = db.get(CommitReceipt, (actor.id, body.idempotency_key))
    if prior:
        if prior.input_hash != input_hash:
            raise HTTPException(409, "This submission key was already used for a different proposal.")
        return prior.result
    lines = allocation.preview(db, body.strategy, body.request_ids)
    triples = [(line["batch_id"], line["request_id"], line["quantity"]) for line in lines]
    if sorted(triples) != sorted(body.expected):
        raise HTTPException(409, "The proposed matches changed. Refresh the preview before submitting.")
    result = {"items": [record(allocation.create(db, actor, body.strategy, line)) for line in lines]}
    db.add(CommitReceipt(actor_id=actor.id, key=body.idempotency_key, input_hash=input_hash, result=result))
    db.commit()
    return result


@router.get("/allocations")
def allocations(actor: Actor, db: Db, paging: Paging):
    return transfers(actor, db, paging)


@router.get("/allocations/{key}")
def allocation_detail(key: int, actor: Actor, db: Db):
    return transfer_view(db, accessible_transfer(db, actor, Transfer.allocation_id == key), detail=True)


@router.get("/transfers")
def transfers(actor: Actor, db: Db, paging: Paging):
    query = transfer_scope(select(Transfer).join(Allocation).join(Request).join(Medicine), actor)
    if paging.status:
        query = query.where(Transfer.state == paging.status)
    if paging.q:
        query = query.where(or_(Medicine.name.icontains(paging.q, autoescape=True), Transfer.ref == paging.q))
    return page(db, query.order_by(Transfer.id.desc()), paging, lambda row: transfer_view(db, row))


@router.get("/transfers/lookup/{reference}")
def lookup(reference: str, actor: Actor, db: Db):
    return transfer_view(db, accessible_transfer(db, actor, Transfer.ref == reference), detail=True)


@router.get("/transfers/{key}")
def transfer_detail(key: int, actor: Actor, db: Db):
    transfer = accessible_transfer(db, actor, Transfer.id == key)
    return transfer_view(db, transfer, detail=True)


@router.get("/transfers/{key}/qr")
def qr(key: int, actor: Actor, db: Db):
    transfer = accessible_transfer(db, actor, Transfer.id == key)
    image = qrcode.make(transfer.ref)
    with io.BytesIO() as out:
        image.save(out, format="PNG")
        return Response(
            out.getvalue(),
            media_type="image/png",
            headers={
                "Content-Disposition": f'attachment; filename="transfer-{key}.png"',
                "Cache-Control": "private, no-store",
            },
        )


@router.post("/transfers/{key}/{action}")
def transition(key: int, action: str, body: Note, actor: Actor, db: Db):
    serialize_writes(db)
    transfer = accessible_transfer(db, actor, Transfer.id == key)
    allocation.advance(db, actor, transfer, action, body.notes)
    db.commit()
    return transfer_view(db, transfer, detail=True)
