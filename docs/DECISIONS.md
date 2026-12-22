# Engineering decisions

| Decision | Reason |
| --- | --- |
| Native Windows startup with a local Python 3.12 environment | Matches the review laptop and avoids container requirements |
| SQLite with WAL and a shared writer lock | Simple, deterministic coordination of stock, demand and audit sequence on one workstation |
| SQLite schema enforced through Alembic | Repeatable database creation with preserved migration history |
| React workspace with related features grouped into tabs and panels | Keeps the research review focused on workflows |
| Max-flow proposed strategy with deterministic traversal | Reaches maximum feasible quantity while remaining explainable and reproducible |
| Server-side JWT revocation | Signing out and disabling accounts revoke issued sessions |
| Database hash chain with offline comparative controls | Provides inspectable local event integrity and a measurable experiment |
| Native Tesseract with explicit uncertainty | Real extraction works offline and preserves the independent human review gate |
| Keep all operational transfers simulated | The prototype evaluates information flow, stock accounting and authorization without real medication handover |

This review workspace uses Tesseract 5.5.3 with English fast model data. The portable release was verified against its published package checksum before extraction into the workspace. The local English data SHA-256 is `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.
