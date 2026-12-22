import hashlib
import json

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from .db import now, record
from .models import Audit, Notification, User

GENESIS = "0" * 64


def canonical(event):
    return json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(event):
    relevant = {key: value for key, value in event.items() if key != "digest"}
    return hashlib.sha256(canonical(relevant).encode("utf-8")).hexdigest()


def append(db, actor, event, entity, entity_id, payload=None):
    last = db.scalar(select(Audit).order_by(Audit.id.desc()).limit(1))
    data = dict(
        id=last.id + 1 if last else 1,
        previous=last.digest if last else GENESIS,
        actor_id=actor.id,
        role=actor.role,
        org_id=actor.org_id,
        event=event,
        entity=entity,
        entity_id=entity_id,
        timestamp=now(),
        payload=jsonable_encoder(payload or {}),
        schema_version=1,
    )
    row = Audit(**data, digest=digest(data))
    db.add(row)
    db.flush()
    return row


def verify(events):
    previous, count = GENESIS, 0
    for event in events:
        count += 1
        if event["id"] != count or event["previous"] != previous or event["digest"] != digest(event):
            return {"valid": False, "events": count, "first_invalid_sequence": count}
        previous = event["digest"]
    return {"valid": True, "events": count, "head": previous}


def ledger(db):
    rows = db.scalars(select(Audit).order_by(Audit.id).execution_options(yield_per=500))
    return verify(record(row) for row in rows)


def notify(db, key, message, link, *, orgs=(), roles=()):
    from sqlalchemy import or_

    people = db.scalars(select(User).where(User.active, or_(User.org_id.in_(orgs), User.role.in_(roles))))
    for person in people:
        exists = db.scalar(
            select(Notification.id).where(Notification.user_id == person.id, Notification.key == key)
        )
        if not exists:
            db.add(Notification(user_id=person.id, key=key, message=message, link=link))
