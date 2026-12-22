"""Fictional records for the local review workspace."""

from sqlalchemy import select

from . import audit
from .db import serialize_writes
from .models import Audit, Organization, Role, User

PROFILES = (
    ("Asterfield Pharmacy", "Pharmacy", "VERIFIED", "Coimbatore", "Tamil Nadu", "Saibaba Colony"),
    ("Bluehaven Community Clinic", "Clinic", "VERIFIED", "Tiruppur", "Tamil Nadu", "Avinashi Road"),
    ("Juniper Vale Hospital", "Hospital", "VERIFIED", "Erode", "Tamil Nadu", "Perundurai Road"),
    (
        "Larkspur Health Trust",
        "Authorized charitable organization",
        "VERIFIED",
        "Salem",
        "Tamil Nadu",
        "Fairlands",
    ),
    (
        "Silverfen Medical Institute",
        "Authorized healthcare institution",
        "VERIFIED",
        "Madurai",
        "Tamil Nadu",
        "Anna Nagar",
    ),
    ("Westgrove Pharmacy", "Pharmacy", "PENDING", "Palakkad", "Kerala", "Kalpathy"),
    ("Cedarshore Community Clinic", "Clinic", "SUSPENDED", "Kochi", "Kerala", "Edappally"),
    ("Maplewick Health Centre", "Clinic", "VERIFIED", "Mysuru", "Karnataka", "Vijayanagar"),
)


def fields(city, state, locality):
    return {"city": city, "state": state, "address": f"{locality} · fictional organization profile"}


def enrich(db):
    """Update only untouched built-in demo profiles and record the enrichment."""
    serialize_writes(db)
    admin = db.scalar(select(User).where(User.email == "admin@medishare.test", User.role == Role.ADMIN))
    if not admin:
        return 0
    changed = 0
    for index, (name, kind, _, city, state, locality) in enumerate(PROFILES, 1):
        org = db.scalar(
            select(Organization).where(
                Organization.registration == f"DEMO-ORG-{index:02}",
                Organization.name == name,
                Organization.kind == kind,
                Organization.email == f"org{index}@medishare.test",
                Organization.city == "Fictional demonstration region",
                Organization.state == "",
                Organization.address == "",
                Organization.contact == "",
                Organization.phone == "",
                Organization.postal_code == "",
            )
        )
        if org is None:
            continue
        exists = db.scalar(
            select(Audit.id).where(
                Audit.entity == "organization",
                Audit.entity_id == org.id,
                Audit.event == "DEMO_ORGANIZATION_SEEDED",
            )
        )
        edited = db.scalar(
            select(Audit.id)
            .where(
                Audit.entity == "organization",
                Audit.entity_id == org.id,
                Audit.event == "ORGANIZATION_AMENDED",
            )
            .limit(1)
        )
        if not exists or edited:
            continue
        profile = fields(city, state, locality)
        for key, value in profile.items():
            setattr(org, key, value)
        audit.append(
            db, admin, "DEMO_PROFILE_ENRICHED", "organization", org.id, {"source": "review setup", **profile}
        )
        changed += 1
    db.commit()
    return changed
