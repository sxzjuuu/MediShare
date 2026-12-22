import csv
import io
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select

from . import rules
from .db import record
from .models import (
    Allocation,
    Batch,
    Extraction,
    Image,
    Medicine,
    OCRField,
    Organization,
    Request,
    Role,
    Transfer,
    TransferEvent,
)
from .security import STAFF, own


def find(db, table, key):
    item = db.get(table, key)
    if item is None:
        raise HTTPException(404, "Record not found.")
    return item


class Pagination:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=100000)] = 1,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        q: Annotated[str, Query(max_length=120)] = "",
        sort: Annotated[str, Query(max_length=40)] = "",
        status: Annotated[str, Query(max_length=40)] = "",
    ):
        self.page, self.limit, self.q, self.sort, self.status = page, limit, q.strip(), sort, status


Paging = Annotated[Pagination, Depends()]


def page(db, query, paging, display=record):
    count = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.execute(query.offset((paging.page - 1) * paging.limit).limit(paging.limit))
    return {
        "items": [display(*row) for row in rows],
        "total": count,
        "page": paging.page,
        "limit": paging.limit,
    }


def scope(query, field, actor):
    return query if actor.role in STAFF else query.where(field == actor.org_id)


def transfer_scope(query, actor, *, approved_only=True):
    if actor.role == Role.DONOR:
        query = query.where(Transfer.source_id == actor.org_id)
    elif actor.role == Role.RECIPIENT:
        query = query.where(Transfer.destination_id == actor.org_id)
    if actor.role not in STAFF and approved_only:
        query = query.where(Transfer.state.not_in(("PENDING_APPROVAL", "REJECTED")))
    return query


def accessible_transfer(db, actor, predicate):
    row = db.scalar(transfer_scope(select(Transfer).where(predicate), actor))
    if row is None:
        raise HTTPException(404, "Transfer not found.")
    return row


def expiry_status(batch, config, current):
    return rules.band(
        batch.expiry, batch.status == "VERIFIED" and batch.expiry_precision != "UNKNOWN", current, config
    )


def batch_view(batch, medicine, organization, config, current):
    evaluation = rules.evaluate(batch, organization.status, config, current)
    band, days = expiry_status(batch, config, current)
    return {
        **record(batch),
        "medicine": medicine.name,
        "strength": medicine.strength,
        "form": medicine.form,
        "unit": medicine.unit,
        "organization": organization.name,
        "eligibility": evaluation["status"],
        "expiry_status": band,
        "days_remaining": days,
        "free": batch.quantity - batch.reserved,
    }


def batch_query(actor):
    return scope(select(Batch, Medicine, Organization).join(Medicine).join(Organization), Batch.org_id, actor)


def request_view(req, medicine, org):
    data = record(req)
    if req.status in ("OPEN", "PARTIALLY_FULFILLED") and req.due < rules.today():
        data["status"] = "EXPIRED"
    return {
        **data,
        "medicine": medicine.name,
        "strength": medicine.strength,
        "form": medicine.form,
        "unit": medicine.unit,
        "organization": org.name,
    }


def one_request(db, actor, key):
    row = find(db, Request, key)
    own(actor, row.org_id, *STAFF)
    return row


def extraction_view(db, extraction_id, actor):
    extraction = find(db, Extraction, extraction_id)
    image = find(db, Image, extraction.image_id)
    own(actor, image.org_id, *STAFF)
    fields = db.scalars(select(OCRField).where(OCRField.extraction_id == extraction_id))
    return {
        **record(extraction),
        "sha256": image.sha256,
        "fields": {item.field: item.value for item in fields},
    }, image


def transfer_view(db, row, detail=False):
    alloc = find(db, Allocation, row.allocation_id)
    batch = find(db, Batch, alloc.batch_id)
    medicine = find(db, Medicine, batch.medicine_id)
    result = {
        **record(row),
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "medicine": medicine.name,
        "quantity": alloc.quantity,
        "unit": medicine.unit,
        "strategy": alloc.strategy,
        "request_id": alloc.request_id,
        "source": find(db, Organization, row.source_id).name,
        "destination": find(db, Organization, row.destination_id).name,
    }
    if detail:
        result["allocation"] = record(alloc)
        result["timeline"] = [
            record(event)
            for event in db.scalars(
                select(TransferEvent).where(TransferEvent.transfer_id == row.id).order_by(TransferEvent.id)
            )
        ]
    return result


def csv_response(name, rows, fields):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(fields)
    for row in rows:
        values = [row.get(field) for field in fields]
        writer.writerow(
            [
                ("'" + v if v.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else v)
                if isinstance(v, str)
                else v
                for v in values
            ]
        )
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
    )
