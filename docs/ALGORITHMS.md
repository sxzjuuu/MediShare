# Algorithms

## OCR and dates

Pillow validates actual file content, limits pixel count, applies EXIF orientation and decodes the supported image. OpenCV converts to grayscale, scales small labels, applies local contrast enhancement, smooths noise and thresholds pixels. Tesseract returns tokens and confidence. The parser groups tokens by printed line, uses explicit field labels and reports the lowest recognized token confidence on the matched line. Critical candidates remain subject to confirmation.

ISO dates have day precision. Month/year expiry is normalized to the final calendar day of the month, while a two-digit year maps into 2000–2099. For non-ISO full dates the parser accepts unambiguous day-first values and marks values with two different valid months as ambiguous. Conflicting printed fields preserve all candidates. The original extraction and image remain attached after correction.

## Three-state eligibility

Every mandatory rule returns PASS, FAIL or UNKNOWN_HOLD. Explicit failures outrank missing or uncertain evidence. PASS requires all applicable checks to pass. Expiry monitoring tracks urgency independently. UTC date boundaries are inclusive at zero and at each policy threshold. A negative number of days means expired.

## Allocation

The same feasibility checks apply to all strategies. Verified donor and recipient, exact normalized medicine identity, strength, form and unit, available quantity, request deadline, shelf life and utilization are mandatory. Outstanding transfers reduce available demand. Only reserved transfers reduce free stock.

FIFO traverses batches by intake time and EEFO traverses by expiry. Both visit requests in ID order. MediShare builds a capacitated bipartite graph. Its residual edges let augmenting paths reroute earlier matches and reach maximum feasible total fulfillment for the graph. Expiry, request priority, due date and larger quantities order candidate traversal. This ordering is deterministic. It does not guarantee a globally optimal secondary objective or minimum fragmentation.

A commit recomputes the preview under the writer lock and compares the quantities to what the reviewer saw. A second submission with the same idempotency key returns the first committed result. Approval, reservation and dispatch revalidate the applicable stock, organization, deadline and quantity constraints.

## Audit chain

Each event stores actor, role, entity, operation, canonical payload, timestamp, schema version, sequence and previous hash. Sorted-key compact UTF-8 JSON represents the full event except for its digest. SHA-256 covers that representation, including the previous digest. Integrity verification walks events in order and reports the first broken sequence. A privileged rewrite can reconstruct an unanchored chain, and a chain alone cannot verify an event's original truth.
