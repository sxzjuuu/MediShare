from collections import deque
from dataclasses import dataclass
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from . import audit, rules
from .db import now, record
from .models import Allocation, Batch, Movement, Organization, Request, Role, Transfer, TransferEvent
from .security import org_verified, require

ACTIVE = ("PENDING_APPROVAL", "APPROVED", "RESERVED", "DISPATCHED", "EXCEPTION")
TRANSITIONS = {
    "approve": ({"PENDING_APPROVAL"}, "APPROVED", (Role.VERIFIER,)),
    "reject": ({"PENDING_APPROVAL"}, "REJECTED", (Role.VERIFIER,)),
    "reserve": ({"APPROVED"}, "RESERVED", (Role.VERIFIER, Role.ADMIN)),
    "dispatch": ({"RESERVED"}, "DISPATCHED", (Role.DONOR,)),
    "receive": ({"DISPATCHED"}, "RECEIVED", (Role.RECIPIENT,)),
    "exception": ({"DISPATCHED"}, "EXCEPTION", (Role.RECIPIENT,)),
    "cancel": (
        {"PENDING_APPROVAL", "APPROVED", "RESERVED"},
        "CANCELLED",
        (Role.ADMIN, Role.VERIFIER, Role.DONOR, Role.RECIPIENT),
    ),
}
EXPLANATIONS = {
    "FIFO": "Oldest intake first among feasible batches.",
    "EEFO": "Earliest expiry first among feasible batches.",
    "MEDISHARE": "Maximum feasible flow with deterministic expiry, demand priority and quantity ordering.",
}


@dataclass(frozen=True)
class Supply:
    id: int
    quantity: int
    days: int
    intake: str


@dataclass(frozen=True)
class Demand:
    id: int
    quantity: int
    priority: int
    due: int


def optimize(strategy, stocks, requests, feasible):
    """Compute integer allocations over a shared feasible-pair graph."""
    if strategy != "MEDISHARE":
        stock_left = {item.id: item.quantity for item in stocks}
        key = (lambda s: (s.intake, s.id)) if strategy == "FIFO" else (lambda s: (s.days, s.intake, s.id))
        ordered = sorted(stocks, key=key)
        result = []
        for request in sorted(requests, key=lambda r: r.id):
            remaining = request.quantity
            for stock in ordered:
                if remaining == 0:
                    break
                if (stock.id, request.id) in feasible and stock_left[stock.id]:
                    quantity = min(remaining, stock_left[stock.id])
                    result.append((stock.id, request.id, quantity))
                    stock_left[stock.id] -= quantity
                    remaining -= quantity
        return result

    # A residual edge permits rerouting previous choices when a later request has fewer options.
    source, sink = ("source", 0), ("sink", 0)
    graph = {source: {}, sink: {}}

    def edge(start, end, capacity):
        graph.setdefault(start, {})[end] = capacity
        graph.setdefault(end, {})[start] = 0

    ordered_requests = sorted(requests, key=lambda r: (-r.priority, r.due, -r.quantity, r.id))
    ordered_stocks = sorted(stocks, key=lambda s: (s.days, -s.quantity, s.intake, s.id))
    for req in ordered_requests:
        edge(("d", req.id), sink, req.quantity)
    pairs = []
    for stock in ordered_stocks:
        start = ("s", stock.id)
        edge(source, start, stock.quantity)
        for req in ordered_requests:
            if (stock.id, req.id) in feasible:
                end = ("d", req.id)
                edge(start, end, min(stock.quantity, req.quantity))
                pairs.append((start, end))

    while True:
        parent = {source: None}
        queue = deque([source])
        while queue and sink not in parent:
            node = queue.popleft()
            for nxt, capacity in graph[node].items():
                if capacity > 0 and nxt not in parent:
                    parent[nxt] = node
                    queue.append(nxt)
        if sink not in parent:
            break
        path = []
        node = sink
        while parent[node] is not None:
            path.append((parent[node], node))
            node = parent[node]
        quantity = min(graph[start][end] for start, end in path)
        for start, end in path:
            graph[start][end] -= quantity
            graph[end][start] += quantity

    return [(start[1], end[1], graph[end][start]) for start, end in pairs if graph[end][start] > 0]


def demand_held(db, request_id, ignore=None):
    query = (
        select(func.coalesce(func.sum(Allocation.quantity), 0))
        .join(Transfer)
        .where(Allocation.request_id == request_id, Transfer.state.in_(ACTIVE))
    )
    if ignore is not None:
        query = query.where(Transfer.id != ignore)
    return db.scalar(query)


def pair_checks(batch, req, stock_status, recipient_status, config, current):
    days = (batch.expiry - current).days if batch.expiry else -1
    return {
        "stock_pass": stock_status == rules.PASS,
        "recipient_verified": recipient_status == "VERIFIED",
        "distinct_organizations": batch.org_id != req.org_id,
        "matching_identity": batch.medicine_id == req.medicine_id,
        "request_open": req.status in {"OPEN", "PARTIALLY_FULFILLED"},
        "deadline_feasible": current + timedelta(days=config.transit_days) <= req.due,
        "shelf_life_feasible": days >= config.transit_days + max(req.utilization_days, req.minimum_days),
    }


def preview(db, strategy, ids):
    current, config = rules.today(), rules.policy(db)
    requests = list(db.scalars(select(Request).where(Request.id.in_(ids)).order_by(Request.id)))
    if {r.id for r in requests} != set(ids):
        raise HTTPException(404, "A selected request was not found.")
    reqs = {req.id: req for req in requests}
    batches = list(
        db.scalars(
            select(Batch).where(
                Batch.medicine_id.in_({r.medicine_id for r in requests}),
                Batch.quantity > Batch.reserved,
                ~Batch.archived,
            )
        )
    )
    orgs = {
        org.id: org.status
        for org in db.scalars(
            select(Organization).where(
                Organization.id.in_({r.org_id for r in requests} | {b.org_id for b in batches})
            )
        )
    }
    stock_states = {b.id: rules.evaluate(b, orgs[b.org_id], config, current)["status"] for b in batches}
    stocks = [
        Supply(b.id, b.quantity - b.reserved, (b.expiry - current).days, b.created_at)
        for b in batches
        if stock_states[b.id] == rules.PASS
    ]
    eligible_batches = {b.id: b for b in batches if stock_states[b.id] == rules.PASS}
    demand = [
        Demand(r.id, r.quantity - r.fulfilled - demand_held(db, r.id), r.priority, (r.due - current).days)
        for r in requests
        if r.status in {"OPEN", "PARTIALLY_FULFILLED"} and orgs[r.org_id] == "VERIFIED"
    ]
    demand = [item for item in demand if item.quantity > 0]
    feasible = {}
    for stock in stocks:
        for item in demand:
            req = reqs[item.id]
            checks = pair_checks(
                eligible_batches[stock.id], req, stock_states[stock.id], orgs[req.org_id], config, current
            )
            if all(checks.values()):
                feasible[stock.id, req.id] = checks
    lines = optimize(strategy, stocks, demand, feasible)
    return [
        {
            "batch_id": b,
            "request_id": r,
            "quantity": q,
            "constraints": feasible[b, r],
            "shelf_life": (eligible_batches[b].expiry - current).days,
            "explanation": EXPLANATIONS[strategy],
            "policy_id": config.id,
        }
        for b, r, q in lines
    ]


def create(db, actor, strategy, line):
    allocation = Allocation(
        batch_id=line["batch_id"],
        request_id=line["request_id"],
        created_by=actor.id,
        quantity=line["quantity"],
        strategy=strategy,
        constraints=line,
    )
    db.add(allocation)
    db.flush()
    batch, request = db.get(Batch, allocation.batch_id), db.get(Request, allocation.request_id)
    transfer = Transfer(
        ref=uuid4().hex, allocation_id=allocation.id, source_id=batch.org_id, destination_id=request.org_id
    )
    db.add(transfer)
    db.flush()
    db.add(TransferEvent(transfer_id=transfer.id, actor_id=actor.id, state="PENDING_APPROVAL", notes=""))
    audit.append(
        db, actor, "ALLOCATION_PROPOSED", "transfer", transfer.id, {"allocation": allocation.id, **line}
    )
    audit.notify(
        db,
        f"approval:{transfer.id}",
        f"Transfer #{transfer.id} requires approval.",
        f"/transfers/{transfer.id}",
        roles=(Role.VERIFIER,),
    )
    return transfer


def move(db, actor, batch, kind, quantity=0, reserved=0, transfer=None):
    batch.quantity += quantity
    batch.reserved += reserved
    db.add(
        Movement(
            batch_id=batch.id,
            transfer_id=transfer.id if transfer else None,
            actor_id=actor.id,
            kind=kind,
            quantity_delta=quantity,
            reserved_delta=reserved,
        )
    )


def advance(db, actor, transfer, action, notes=""):
    if action not in TRANSITIONS:
        raise HTTPException(404, "Transfer action not found.")
    prior, next_state, roles = TRANSITIONS[action]
    require(actor, *roles)
    if actor.role == Role.DONOR and actor.org_id != transfer.source_id:
        raise HTTPException(404, "Transfer not found.")
    if actor.role == Role.RECIPIENT and actor.org_id != transfer.destination_id:
        raise HTTPException(404, "Transfer not found.")
    if transfer.state not in prior:
        raise HTTPException(409, f"Cannot {action} a transfer in state {transfer.state}.")
    allocation = db.get(Allocation, transfer.allocation_id)
    batch, req = db.get(Batch, allocation.batch_id), db.get(Request, allocation.request_id)
    quantity = allocation.quantity
    if action in {"approve", "reject"} and actor.id in {allocation.created_by, batch.created_by}:
        raise HTTPException(403, "An independent verifier is required.")
    if action in {"reject", "exception", "cancel"} and not notes:
        raise HTTPException(422, "Enter a reason for this decision.")
    if action in {"approve", "reserve", "dispatch"}:
        current, config = rules.today(), rules.policy(db)
        recipient = db.get(Organization, req.org_id)
        checks = pair_checks(
            batch,
            req,
            rules.for_batch(db, batch, current, config)["status"],
            recipient.status,
            config,
            current,
        )
        if not all(checks.values()):
            failures = ", ".join(key.replace("_", " ") for key, value in checks.items() if not value)
            raise HTTPException(409, f"Transfer failed revalidation: {failures}.")
        available = batch.reserved if action == "dispatch" else batch.quantity - batch.reserved
        if (
            available < quantity
            or req.quantity - req.fulfilled - demand_held(db, req.id, transfer.id) < quantity
        ):
            raise HTTPException(409, "Stock or outstanding demand is insufficient.")
    if action in {"receive", "exception"} and not org_verified(db, transfer.destination_id):
        raise HTTPException(403, "Recipient organization verification is required.")
    if action == "approve":
        transfer.approved_by, transfer.approved_at = actor.id, now()
    elif action == "reserve":
        move(db, actor, batch, "RESERVED", reserved=quantity, transfer=transfer)
    elif action == "dispatch":
        transfer.dispatched_by, transfer.dispatched_at = actor.id, now()
        move(db, actor, batch, "DISPATCHED", quantity=-quantity, reserved=-quantity, transfer=transfer)
    elif action == "receive":
        transfer.received_by, transfer.received_at = actor.id, now()
        req.fulfilled += quantity
        req.status = "FULFILLED" if req.fulfilled == req.quantity else "PARTIALLY_FULFILLED"
    elif action == "cancel" and transfer.state == "RESERVED":
        move(db, actor, batch, "RELEASED", reserved=-quantity, transfer=transfer)
    transfer.state = next_state
    db.add(TransferEvent(transfer_id=transfer.id, actor_id=actor.id, state=next_state, notes=notes))
    event = audit.append(
        db, actor, f"TRANSFER_{next_state}", "transfer", transfer.id, {"quantity": quantity, "notes": notes}
    )
    audit.notify(
        db,
        f"transfer:{event.id}",
        f"Transfer #{transfer.id} is {next_state.lower().replace('_', ' ')}.",
        f"/transfers/{transfer.id}",
        orgs=(transfer.source_id, transfer.destination_id),
    )
    return record(transfer)
