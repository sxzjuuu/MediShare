# Requirements traceability

| Survey gap or question | Module | Code | Verification and metric |
| --- | --- | --- | --- |
| End-to-end research workflow | Intake, review and simulated handover | `inventory_api.py`, `distribution_api.py`, `allocation.py` | API integration and Playwright four-role workflow, on-hand and fulfillment balances |
| Confidence and ambiguous package evidence | OCR and reviewer workspace | `ocr.py`, `inventory.tsx` | Fixture extraction, raw evidence preservation and six annotated label observations |
| Uncertainty-aware mandatory checks | Eligibility and expiry | `rules.py`, `inventory_api.py` | Parameterized date and band tests, 14 labeled eligibility scenarios, transaction gate tests |
| Comparison with allocation baselines | Shared-feasibility FIFO, EEFO and max-flow | `allocation.py`, `research.py` | Fixed-seed scenario results, matched quantity, violations and fragmentation |
| Trust boundaries and traceability | Approval, transfer events, QR and audit | `security.py`, `allocation.py`, `audit.py`, `distribution_api.py` | Access control, concurrent reservation, double-action prevention, tamper fixture |
| Contextual and regulatory validation | Synthetic workspace | `seed.py`, prototype notices | Future institutional and domain validation. No real-world transfer claims. |
