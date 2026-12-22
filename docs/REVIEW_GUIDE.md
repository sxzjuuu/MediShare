# First-review demonstration

## Problem and proposed workflow

The project survey identifies separate work on package recognition, expiry monitoring, inventory coordination and traceability. MediShare puts these components into one synthetic workflow. OCR captures visible fields. Independent reviewers resolve uncertainty. Only current PASS batches can enter a feasible proposal, and a separate approval, reservation, dispatch and receipt sequence governs the simulated handover.

## Setup

Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1` from the project root. Open `http://localhost:5173`. Switch roles with the account menu or use separate browser profiles. The demo buttons fill the credentials and leave sign-in under the presenter's control. All four demo accounts use `MediShareDemo!2026` by default.

## Demonstration sequence

1. Start as **Admin** and identify batches nearing expiry, pending decisions, and confirmed simulated receipts. Point out that the allocation comparison comes from the latest saved run and that receipt quantities remain grouped by package unit. Then switch to **Donor**, open Smart Scanner, upload `research/fixtures/label-01.png` and run OCR. Review the raw text, candidate dates and confidence. Open the populated batch form. Use strength `5 mg`, form `Tablet`, unit `Strip`, quantity `25` and a synthetic storage declaration. Save and submit for verification.
2. Use **Verifier** to open the queue and compare captured text with the package image. Confirm the critical fields. For the synthetic walk-through, record an intact package, verified seal, source and storage, a clear recall result and the standard category. Inspect the rule results. To illustrate uncertainty, leave storage or recall unknown on another batch.
3. Use **Recipient** to submit an exact request for `Aster Demo`, `5 mg`, `Tablet`, `Strip` with quantity `15`, a deadline 14 days away and expected utilization of 7 days. If the printed date has passed since the original review, use a current synthetic manual batch and match its exact identity in the request.
4. Use **Admin** to select the request in Allocations. Preview FIFO, EEFO or MediShare. Submit the plan for approval. Show the pending proposal before reserving stock.
5. Use **Verifier** to approve and reserve. Show that reservation lowers unreserved stock while the on-hand quantity stays constant.
6. Use **Donor** to confirm dispatch. Use **Recipient** to confirm receipt. Verify the stock movement, request fulfillment, transfer timeline and protected QR lookup.
7. Use **Admin** to verify the ledger. Open the saved allocation comparison in the Research Laboratory. Show the matched EEFO and MediShare results, the scenario count and seed, then inspect the methodology and raw observations. Export CSV or JSON. Run the Audit experiment to show controlled tamper detection in an isolated copy.

## Measured research results

| Experiment | Observed result |
| --- | --- |
| OCR | Six of six correct for medicine name, batch number and expiry extraction, including the correct hold on the deliberately ambiguous date. One of six fixtures triggered the correction flag. |
| Eligibility and expiry | Fourteen of fourteen expected decisions, zero false PASS results and 11 ineligible rule outcomes blocked by the gate. |
| Allocation | FIFO fulfilled 14,107 of 21,795 eligible units (64.73%). EEFO and MediShare both fulfilled 14,546 (66.74%). All three had zero eligibility violations in the benchmark. |
| Audit | The original 500-event chain verified, and all 20 controlled payload changes were detected. |
| System | The run made 100 serial in-process liveness requests with zero failures. Median was 8.30 ms and P95 was 11.39 ms on the review machine. |

Source data, observations and machine-specific timing are in [research results](../research/results). The test evidence and current execution caveats are in [Testing](TESTING.md).

## Questions reviewers may ask

| Question | Answer |
| --- | --- |
| Why require review when OCR confidence is high? | Confidence reflects recognition of visible text. The reviewer separately confirms critical fields and reviews the evidence used by the workflow. |
| Can a near-expiry batch be eligible? | It depends on configured minimum shelf life and the proposed transit and utilization interval. Urgency and eligibility are evaluated separately. |
| Did MediShare beat EEFO? | Both served the same total demand in this benchmark. MediShare produced 410 allocation lines versus EEFO's 412, while its fragmentation metric was higher under the chosen definition. |
| What prevents two reservations from spending the same stock? | The reservation transaction takes a writer lock, rechecks free stock and demand, and commits changes with the transfer event and audit record. |
| Is a valid audit chain proof that the handover happened? | It verifies consistency of the recorded sequence against its stored hashes. Input truth and protection against wholesale privileged rewrites need separate controls. |
| What remains for field use? | Representative field data, appropriate institutional and domain review, security and infrastructure assessment, and a completed discrepancy reconciliation workflow. |

See [Known limitations](KNOWN_LIMITATIONS.md) for the remaining scope.
