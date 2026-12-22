from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import Role

Text = Annotated[str, Field(min_length=1, max_length=160)]
Short = Annotated[str, Field(max_length=160)]
Notes = Annotated[str, Field(max_length=1500)]
Qty = Annotated[int, Field(gt=0, le=1_000_000, strict=True)]
Days = Annotated[int, Field(ge=0, le=1095, strict=True)]
Evidence = Literal["UNKNOWN", "VERIFIED", "FAILED"]
Strategy = Literal["FIFO", "EEFO", "MEDISHARE"]
OrgStatus = Literal["PENDING", "VERIFIED", "REJECTED", "SUSPENDED"]
OrgKind = Literal[
    "Hospital",
    "Pharmacy",
    "Clinic",
    "Authorized healthcare institution",
    "Authorized charitable organization",
]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Identity(Payload):
    name: Text
    strength: Text
    form: Text
    unit: Text


class BatchInput(Identity):
    generic_name: Short = ""
    manufacturer: Short = ""
    batch_number: Text
    manufactured: date | None = None
    expiry: date | None = None
    original_expiry: Short = ""
    expiry_precision: Literal["DAY", "MONTH", "UNKNOWN"] = "UNKNOWN"
    quantity: Qty
    storage_declaration: Notes = ""
    extraction_id: int | None = None


class Note(Payload):
    notes: Notes = ""


class BatchReview(Note):
    corrected: BatchInput | None = None
    critical_confirmed: bool = False
    package: Literal["UNKNOWN", "INTACT", "DAMAGED"] = "UNKNOWN"
    seal: Evidence = "UNKNOWN"
    storage: Evidence = "UNKNOWN"
    source: Evidence = "UNKNOWN"
    recall: Literal["UNKNOWN", "CLEAR", "RECALLED"] = "UNKNOWN"
    category: Literal["UNKNOWN", "STANDARD", "PROHIBITED"] = "UNKNOWN"


class RequestInput(Identity):
    quantity: Qty
    due: date
    utilization_days: Days
    minimum_days: Days = 0
    priority: Annotated[int, Field(ge=1, le=3, strict=True)] = 2
    notes: Notes = ""


class PlanInput(Payload):
    strategy: Strategy
    request_ids: Annotated[list[int], Field(min_length=1, max_length=100)]


class CommitInput(PlanInput):
    expected: Annotated[list[tuple[int, int, Qty]], Field(min_length=1, max_length=300)]
    idempotency_key: Annotated[str, Field(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9-]+$")]


class OrgInput(Payload):
    name: Text
    kind: OrgKind
    registration: Text
    contact: Short = ""
    email: Short = ""
    phone: Short = ""
    address: Notes = ""
    city: Short = ""
    state: Short = ""
    postal_code: Short = ""


class OrgStatusInput(Note):
    status: OrgStatus


class UserInput(Payload):
    email: Annotated[str, Field(min_length=5, max_length=200, pattern=r"^[^ @]+@[^ @]+\.[^ @]+$")]
    name: Text
    password: Annotated[str, Field(min_length=12, max_length=128)]
    role: Role
    org_id: int | None = None


class UserStatus(Payload):
    active: bool


class PolicyInput(Payload):
    min_days: Days
    transit_days: Days
    require_seal: bool
    critical_days: Days
    soon_days: Days
    monitor_days: Days

    @model_validator(mode="after")
    def ordered(self):
        if not self.critical_days < self.soon_days < self.monitor_days:
            raise ValueError("Expiry band thresholds must increase.")
        return self
