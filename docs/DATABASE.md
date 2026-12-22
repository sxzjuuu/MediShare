# Database

Alembic revision 0001 freezes the initial schema. SQLite enables foreign keys and WAL. Branches that change operational state take a database writer lock before reading the resource state. The lock serializes concurrent allocations, reservations, transfer actions and audit appends. PostgreSQL execution has not been tested.

```mermaid
erDiagram
    organizations ||--o{ users : employs
    organizations ||--o{ organization_verifications : records
    organizations ||--o{ medicine_batches : owns
    medicine_catalog ||--o{ medicine_batches : identifies
    medicine_catalog ||--o{ medicine_requests : identifies
    organizations ||--o{ medicine_requests : requests
    medicine_images ||--|| ocr_extractions : provides
    ocr_extractions ||--o{ ocr_field_results : captures
    ocr_extractions |o--o| medicine_batches : supports
    medicine_batches ||--o{ verification_records : reviews
    medicine_batches ||--o{ eligibility_evaluations : evaluates
    eligibility_policies ||--o{ eligibility_evaluations : governs
    eligibility_evaluations ||--o{ eligibility_rule_results : explains
    medicine_requests ||--o{ allocations : fills
    medicine_batches ||--o{ allocations : supplies
    allocations ||--|| transfers : creates
    transfers ||--o{ transfer_events : records
    medicine_batches ||--o{ stock_movements : records
    transfers |o--o{ stock_movements : causes
    users ||--o{ notifications : receives
    users ||--o{ audit_events : acts
    research_experiments ||--|| research_results : stores
```

`quantity` is physically on hand in the synthetic donor ledger. `reserved` is part of on-hand stock and `free = quantity - reserved`. An approved proposal changes neither stock field. Reservation increases the reserved balance. Dispatch decreases both on-hand and reserved balances by the transfer quantity. Cancellation in RESERVED releases the reservation. Receipt increases fulfilled request quantity. A reported discrepancy preserves the dispatched quantity and holds demand until an authorized resolution workflow is added. Database checks enforce `quantity >= reserved >= 0` and valid demand fulfillment bounds.

Batch references and source images are preserved on archive. Review history contains snapshots of material fields. Audit timestamps and expiry evaluation use UTC. SQLite indexes cover organizational ownership, medicine identity, batch, expiry, status and foreign keys used for lookup.
