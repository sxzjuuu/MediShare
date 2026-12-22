from datetime import date
from enum import StrEnum

from sqlalchemy import JSON, CheckConstraint, Date, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column as col

from .db import Base, now


class Role(StrEnum):
    ADMIN = "PLATFORM_ADMIN"
    DONOR = "DONOR"
    RECIPIENT = "RECIPIENT"
    VERIFIER = "VERIFIER"


class WriteLock(Base):
    __tablename__ = "write_lock"
    id: Mapped[int] = col(primary_key=True)


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = col(primary_key=True)
    name: Mapped[str] = col(String(160), unique=True)
    kind: Mapped[str]
    registration: Mapped[str] = col(String(100), unique=True)
    contact: Mapped[str] = col(default="")
    email: Mapped[str] = col(default="")
    phone: Mapped[str] = col(default="")
    address: Mapped[str] = col(default="")
    city: Mapped[str] = col(default="")
    state: Mapped[str] = col(default="")
    postal_code: Mapped[str] = col(default="")
    status: Mapped[str] = col(index=True, default="PENDING")
    created_at: Mapped[str] = col(default=now)
    updated_at: Mapped[str] = col(default=now, onupdate=now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = col(primary_key=True)
    email: Mapped[str] = col(String(200), unique=True)
    name: Mapped[str]
    role: Mapped[str]
    password_hash: Mapped[str]
    org_id: Mapped[int | None] = col(ForeignKey("organizations.id"), index=True)
    active: Mapped[bool] = col(default=True)


class LoginSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = col(String(40), primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"), index=True)
    expires: Mapped[int]


class OrgReview(Base):
    __tablename__ = "organization_verifications"
    id: Mapped[int] = col(primary_key=True)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    actor_id: Mapped[int] = col(ForeignKey("users.id"))
    status: Mapped[str]
    notes: Mapped[str]
    created_at: Mapped[str] = col(default=now)


class Medicine(Base):
    __tablename__ = "medicine_catalog"
    __table_args__ = (UniqueConstraint("identity", "strength", "form", "unit"),)
    id: Mapped[int] = col(primary_key=True)
    name: Mapped[str]
    identity: Mapped[str] = col(index=True)
    strength: Mapped[str]
    form: Mapped[str]
    unit: Mapped[str]


class Image(Base):
    __tablename__ = "medicine_images"
    id: Mapped[int] = col(primary_key=True)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    filename: Mapped[str] = col(unique=True)
    sha256: Mapped[str]
    created_at: Mapped[str] = col(default=now)


class Extraction(Base):
    __tablename__ = "ocr_extractions"
    id: Mapped[int] = col(primary_key=True)
    image_id: Mapped[int] = col(ForeignKey("medicine_images.id"), unique=True)
    raw: Mapped[str]
    milliseconds: Mapped[float]
    created_at: Mapped[str] = col(default=now)


class OCRField(Base):
    __tablename__ = "ocr_field_results"
    id: Mapped[int] = col(primary_key=True)
    extraction_id: Mapped[int] = col(ForeignKey("ocr_extractions.id"), index=True)
    field: Mapped[str]
    value: Mapped[dict] = col(JSON)


class Batch(Base):
    __tablename__ = "medicine_batches"
    __table_args__ = (
        CheckConstraint("quantity >= reserved AND reserved >= 0"),
        Index("ix_batch_org_expiry", "org_id", "expiry"),
    )
    id: Mapped[int] = col(primary_key=True)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    medicine_id: Mapped[int] = col(ForeignKey("medicine_catalog.id"), index=True)
    created_by: Mapped[int] = col(ForeignKey("users.id"))
    extraction_id: Mapped[int | None] = col(ForeignKey("ocr_extractions.id"), unique=True)
    generic_name: Mapped[str] = col(default="")
    manufacturer: Mapped[str] = col(default="")
    batch_number: Mapped[str] = col(index=True)
    manufactured: Mapped[date | None] = col(Date)
    expiry: Mapped[date | None] = col(Date, index=True)
    original_expiry: Mapped[str] = col(default="")
    expiry_precision: Mapped[str] = col(default="UNKNOWN")
    quantity: Mapped[int]
    reserved: Mapped[int] = col(default=0)
    package: Mapped[str] = col(default="UNKNOWN")
    seal: Mapped[str] = col(default="UNKNOWN")
    storage_declaration: Mapped[str] = col(default="")
    storage: Mapped[str] = col(default="UNKNOWN")
    source: Mapped[str] = col(default="UNKNOWN")
    recall: Mapped[str] = col(default="UNKNOWN")
    category: Mapped[str] = col(default="UNKNOWN")
    status: Mapped[str] = col(index=True, default="DRAFT")
    archived: Mapped[bool] = col(default=False)
    created_at: Mapped[str] = col(default=now)
    updated_at: Mapped[str] = col(default=now, onupdate=now)


class Review(Base):
    __tablename__ = "verification_records"
    id: Mapped[int] = col(primary_key=True)
    batch_id: Mapped[int] = col(ForeignKey("medicine_batches.id"), index=True)
    actor_id: Mapped[int] = col(ForeignKey("users.id"))
    original: Mapped[dict] = col(JSON)
    corrected: Mapped[dict] = col(JSON)
    notes: Mapped[str]
    status: Mapped[str]
    created_at: Mapped[str] = col(default=now)


class Policy(Base):
    __tablename__ = "eligibility_policies"
    id: Mapped[int] = col(primary_key=True)
    min_days: Mapped[int]
    transit_days: Mapped[int]
    require_seal: Mapped[bool]
    critical_days: Mapped[int] = col(default=7)
    soon_days: Mapped[int] = col(default=30)
    monitor_days: Mapped[int] = col(default=90)
    created_at: Mapped[str] = col(default=now)


class Evaluation(Base):
    __tablename__ = "eligibility_evaluations"
    id: Mapped[int] = col(primary_key=True)
    batch_id: Mapped[int] = col(ForeignKey("medicine_batches.id"), index=True)
    policy_id: Mapped[int] = col(ForeignKey("eligibility_policies.id"))
    status: Mapped[str] = col(index=True)
    created_at: Mapped[str] = col(default=now)


class RuleResult(Base):
    __tablename__ = "eligibility_rule_results"
    id: Mapped[int] = col(primary_key=True)
    evaluation_id: Mapped[int] = col(ForeignKey("eligibility_evaluations.id"), index=True)
    rule: Mapped[str]
    status: Mapped[str]
    explanation: Mapped[str]


class Request(Base):
    __tablename__ = "medicine_requests"
    __table_args__ = (CheckConstraint("quantity > 0 AND fulfilled >= 0 AND fulfilled <= quantity"),)
    id: Mapped[int] = col(primary_key=True)
    org_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    medicine_id: Mapped[int] = col(ForeignKey("medicine_catalog.id"), index=True)
    quantity: Mapped[int]
    fulfilled: Mapped[int] = col(default=0)
    due: Mapped[date] = col(Date, index=True)
    utilization_days: Mapped[int]
    minimum_days: Mapped[int]
    priority: Mapped[int]
    notes: Mapped[str]
    status: Mapped[str] = col(index=True, default="OPEN")
    created_at: Mapped[str] = col(default=now)


class Allocation(Base):
    __tablename__ = "allocations"
    id: Mapped[int] = col(primary_key=True)
    batch_id: Mapped[int] = col(ForeignKey("medicine_batches.id"), index=True)
    request_id: Mapped[int] = col(ForeignKey("medicine_requests.id"), index=True)
    created_by: Mapped[int] = col(ForeignKey("users.id"))
    quantity: Mapped[int] = col(CheckConstraint("quantity > 0"))
    strategy: Mapped[str]
    version: Mapped[str] = col(default="1.0")
    constraints: Mapped[dict] = col(JSON)
    created_at: Mapped[str] = col(default=now)


class CommitReceipt(Base):
    __tablename__ = "allocation_commit_receipts"
    actor_id: Mapped[int] = col(ForeignKey("users.id"), primary_key=True)
    key: Mapped[str] = col(String(64), primary_key=True)
    input_hash: Mapped[str]
    result: Mapped[dict] = col(JSON)


class Transfer(Base):
    __tablename__ = "transfers"
    id: Mapped[int] = col(primary_key=True)
    ref: Mapped[str] = col(String(40), unique=True)
    allocation_id: Mapped[int] = col(ForeignKey("allocations.id"), unique=True)
    source_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    destination_id: Mapped[int] = col(ForeignKey("organizations.id"), index=True)
    state: Mapped[str] = col(index=True, default="PENDING_APPROVAL")
    approved_by: Mapped[int | None] = col(ForeignKey("users.id"))
    approved_at: Mapped[str | None]
    dispatched_by: Mapped[int | None] = col(ForeignKey("users.id"))
    dispatched_at: Mapped[str | None]
    received_by: Mapped[int | None] = col(ForeignKey("users.id"))
    received_at: Mapped[str | None]
    created_at: Mapped[str] = col(default=now)


class TransferEvent(Base):
    __tablename__ = "transfer_events"
    id: Mapped[int] = col(primary_key=True)
    transfer_id: Mapped[int] = col(ForeignKey("transfers.id"), index=True)
    actor_id: Mapped[int] = col(ForeignKey("users.id"))
    state: Mapped[str]
    notes: Mapped[str]
    created_at: Mapped[str] = col(default=now)


class Movement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = col(primary_key=True)
    batch_id: Mapped[int] = col(ForeignKey("medicine_batches.id"), index=True)
    transfer_id: Mapped[int | None] = col(ForeignKey("transfers.id"))
    actor_id: Mapped[int] = col(ForeignKey("users.id"))
    kind: Mapped[str]
    quantity_delta: Mapped[int]
    reserved_delta: Mapped[int]
    created_at: Mapped[str] = col(default=now)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "key"),)
    id: Mapped[int] = col(primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"), index=True)
    key: Mapped[str]
    message: Mapped[str]
    link: Mapped[str]
    read: Mapped[bool] = col(default=False)
    created_at: Mapped[str] = col(default=now)


class Audit(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = col(primary_key=True, autoincrement=False)
    actor_id: Mapped[int] = col(ForeignKey("users.id"))
    role: Mapped[str]
    org_id: Mapped[int | None] = col(ForeignKey("organizations.id"))
    event: Mapped[str] = col(index=True)
    entity: Mapped[str] = col(index=True)
    entity_id: Mapped[int]
    timestamp: Mapped[str]
    payload: Mapped[dict] = col(JSON)
    previous: Mapped[str]
    digest: Mapped[str]
    schema_version: Mapped[int]


class Experiment(Base):
    __tablename__ = "research_experiments"
    id: Mapped[int] = col(primary_key=True)
    kind: Mapped[str] = col(index=True)
    dataset: Mapped[str]
    dataset_size: Mapped[int]
    seed: Mapped[int]
    version: Mapped[str] = col(default="1.0")
    software_version: Mapped[str] = col(default="0.1.0")
    configuration: Mapped[dict] = col(JSON)
    started_at: Mapped[str]
    ended_at: Mapped[str]
    limitations: Mapped[str]


class ResearchResult(Base):
    __tablename__ = "research_results"
    experiment_id: Mapped[int] = col(ForeignKey("research_experiments.id"), primary_key=True)
    metrics: Mapped[dict] = col(JSON)
    raw: Mapped[list] = col(JSON)
