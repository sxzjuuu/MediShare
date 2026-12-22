# Architecture

## System

```mermaid
flowchart LR
    Browser["React role workspaces"] -->|JSON and multipart| API["Versioned FastAPI"]
    API --> Auth["Role and organization enforcement"]
    Auth --> Services["Inventory, eligibility, redistribution and research"]
    Services --> DB[("SQLite operational database")]
    Services --> Files[("Local package image evidence")]
    Services --> OCR["Local Tesseract process"]
    Services --> Ledger["Hash-chained audit append"]
    Ledger --> DB
```

## OCR evidence

```mermaid
flowchart LR
    Upload --> Validate --> Orient --> Preprocess --> Tesseract --> Parse
    Parse --> Raw["Preserved text and confidence"]
    Parse --> Candidates["Candidate values and uncertainty"]
    Raw --> Review["Authorized human verification"]
    Candidates --> Review
    Review --> Decision["Versioned review and eligibility evidence"]
```

## Eligibility

```mermaid
flowchart TD
    Evidence["Batch, organization, clock and policy"] --> Rules["Evaluate every mandatory rule"]
    Rules --> Failure{"Any explicit failure?"}
    Failure -- Yes --> Fail
    Failure -- No --> Missing{"Any evidence missing?"}
    Missing -- Yes --> Hold
    Missing -- No --> Pass
    Pass --> Pair["Check recipient, compatibility, deadline and utilization"]
```

## Allocation

```mermaid
flowchart LR
    Demand["Open demand less outstanding commitments"] --> Graph
    Stock["Currently eligible unreserved stock"] --> Graph["Feasible stock-request graph"]
    Graph --> Strategies["FIFO, EEFO or maximum flow"]
    Strategies --> Preview["Dry-run preview"]
    Preview --> Commit["Recompute under transactional lock"]
    Commit --> Proposals["Pending human approval"]
```

## Transfer state machine

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> APPROVED
    PENDING_APPROVAL --> REJECTED
    PENDING_APPROVAL --> CANCELLED
    APPROVED --> RESERVED
    APPROVED --> CANCELLED
    RESERVED --> CANCELLED
    RESERVED --> DISPATCHED
    DISPATCHED --> RECEIVED
    DISPATCHED --> EXCEPTION
```

## Audit

```mermaid
sequenceDiagram
    participant API
    participant DB
    participant Ledger
    API->>DB: Acquire shared writer lock
    API->>DB: Validate and stage business mutation
    API->>Ledger: Append actor, entity and event payload
    Ledger->>DB: Read previous digest and insert new event
    API->>DB: Commit mutation, audit and notification together
```
