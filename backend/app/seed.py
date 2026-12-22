import argparse
import os
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import allocation, audit, rules
from .db import engine, serialize_writes
from .demo_profiles import PROFILES, enrich, fields
from .models import Batch, Medicine, Movement, Organization, Request, Role, User
from .security import DEMO, hasher


def seed(db, clock=None):
    if not DEMO:
        raise RuntimeError("Demo seeding requires MEDISHARE_MODE=demo.")
    serialize_writes(db)
    if db.scalar(select(User.id).limit(1)):
        return False
    current = clock or rules.today()
    orgs = [
        Organization(
            name=name,
            kind=kind,
            status=status,
            registration=f"DEMO-ORG-{index:02}",
            email=f"org{index}@medishare.test",
            **fields(city, state, locality),
        )
        for index, (name, kind, status, city, state, locality) in enumerate(PROFILES, 1)
    ]
    db.add_all(orgs)
    db.flush()
    password = os.getenv("MEDISHARE_DEMO_PASSWORD", "MediShareDemo!2026")
    users = [
        User(
            email=f"{username}@medishare.test",
            name=name,
            role=role,
            org_id=org.id if org else None,
            password_hash=hasher.hash(password),
        )
        for username, name, role, org in (
            ("admin", "Alex Morgan", Role.ADMIN, None),
            ("donor", "Devika Rao", Role.DONOR, orgs[0]),
            ("recipient", "Robin Shah", Role.RECIPIENT, orgs[1]),
            ("verifier", "Sam Iyer", Role.VERIFIER, None),
        )
    ]
    db.add_all(users)
    db.flush()
    admin, donor, recipient, verifier = users
    for org in orgs:
        audit.append(
            db,
            admin,
            "DEMO_ORGANIZATION_SEEDED",
            "organization",
            org.id,
            {"name": org.name, "status": org.status},
        )

    items = [
        Medicine(name=name, identity=name.casefold(), strength=strength, form=form, unit=unit)
        for name, strength, form, unit in (
            ("Demo Paracetamol", "500 mg", "Tablet", "Strip"),
            ("Demo Cetirizine", "10 mg", "Tablet", "Strip"),
            ("Demo Oral Rehydration Salts", "20.5 g", "Powder", "Sachet"),
            ("Demo Vitamin C", "250 mg", "Tablet", "Bottle"),
            ("Demo Zinc", "20 mg", "Tablet", "Strip"),
            ("Demo Saline", "0.9%", "Solution", "Bottle"),
        )
    ]
    db.add_all(items)
    db.flush()
    for index in range(48):
        item = items[index % len(items)]
        days = (45, 66, 28, 108, 8, 55, -14, 19, 65, 120, 4, 95)[index % 12]
        expiry = current + timedelta(days=days)
        status = "PENDING" if index % 11 == 6 else "DRAFT" if index % 13 == 9 else "VERIFIED"
        batch = Batch(
            org_id=orgs[0 if index < 30 else 2 if index % 2 else 5].id,
            created_by=donor.id if index < 30 else admin.id,
            medicine_id=item.id,
            batch_number=f"MS-{2600 + index}",
            manufacturer="Fictional Laboratory",
            expiry=None if index == 12 else expiry,
            original_expiry="04/05/2027" if index == 12 else expiry.isoformat(),
            expiry_precision="UNKNOWN" if index == 12 else "DAY",
            quantity=36 + (index * 17) % 120,
            package="DAMAGED" if index % 10 == 7 else "INTACT",
            seal="VERIFIED",
            source="VERIFIED",
            storage="UNKNOWN" if index % 9 == 8 else "VERIFIED",
            storage_declaration="Synthetic ambient storage declaration.",
            recall="UNKNOWN" if index % 13 == 8 else "RECALLED" if index == 26 else "CLEAR",
            category="STANDARD",
            status=status,
            created_at=f"{(current - timedelta(days=60 - index)).isoformat()}T09:00:00+00:00",
        )
        db.add(batch)
        db.flush()
        db.add(
            Movement(
                batch_id=batch.id,
                actor_id=donor.id if index < 30 else admin.id,
                kind="INTAKE",
                quantity_delta=batch.quantity,
                reserved_delta=0,
            )
        )
        audit.append(
            db,
            donor if index < 30 else admin,
            "DEMO_BATCH_INTAKE",
            "batch",
            batch.id,
            {"quantity": batch.quantity},
        )
        if status == "PENDING":
            audit.notify(
                db,
                f"seed-review:{batch.id}",
                f"Batch {batch.batch_number} needs verification.",
                f"/verification/{batch.id}",
                roles=(Role.VERIFIER,),
            )
        label, _ = rules.band(
            batch.expiry,
            status == "VERIFIED" and batch.expiry_precision != "UNKNOWN",
            current,
            rules.policy(db),
        )
        if label in ("EXPIRED", "CRITICAL", "EXPIRING_SOON"):
            audit.notify(
                db,
                f"expiry:{batch.id}:{batch.expiry}:{label}",
                f"Batch {batch.batch_number}: {label.lower().replace('_', ' ')}.",
                f"/inventory/{batch.id}",
                orgs=(batch.org_id,),
            )

    requests = []
    for index in range(18):
        row = Request(
            org_id=orgs[1 if index < 12 else 3].id,
            medicine_id=items[index % len(items)].id,
            quantity=48 + (index * 11) % 74,
            due=current + timedelta(days=10 + index % 15),
            utilization_days=7 + index % 15,
            minimum_days=10,
            priority=1 + index % 3,
            notes="Synthetic training request. Do not use for patient care.",
        )
        db.add(row)
        db.flush()
        requests.append(row)
        audit.append(
            db,
            recipient if index < 12 else admin,
            "DEMO_REQUEST_CREATED",
            "request",
            row.id,
            {"quantity": row.quantity},
        )
    for index, target in ((0, "approve"), (1, "dispatch"), (2, "receive"), (3, "pending")):
        req = requests[index]
        home_batches = list(
            db.scalars(
                select(Batch).where(Batch.org_id == donor.org_id, Batch.medicine_id == req.medicine_id)
            )
        )
        batch = next(item for item in home_batches if rules.for_batch(db, item)["status"] == rules.PASS)
        checks = allocation.pair_checks(batch, req, rules.PASS, "VERIFIED", rules.policy(db), rules.today())
        if not all(checks.values()):
            continue
        transfer = allocation.create(
            db,
            admin,
            "EEFO",
            {
                "batch_id": batch.id,
                "request_id": req.id,
                "quantity": 12,
                "constraints": checks,
                "explanation": allocation.EXPLANATIONS["EEFO"],
            },
        )
        for action, actor in (
            ("approve", verifier),
            ("reserve", verifier),
            ("dispatch", donor),
            ("receive", recipient),
        ):
            if target == "pending":
                break
            allocation.advance(db, actor, transfer, action, "Synthetic demonstration transition.")
            if action == target:
                break
    db.commit()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--clock", type=date.fromisoformat)
    parser.add_argument("--enrich-profiles", action="store_true")
    args = parser.parse_args()
    with Session(engine) as db:
        if args.enrich_profiles:
            if not DEMO:
                parser.error("Profile enrichment requires MEDISHARE_MODE=demo.")
            print(f"Enriched {enrich(db)} untouched built-in demo profiles.")
            raise SystemExit(0)
        print(
            "Demo data created."
            if seed(db, args.clock)
            else "Database already has users. No records were overwritten."
        )
