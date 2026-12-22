# Security

The prototype keeps the backend authoritative for role, account status and organization access. Staff access is explicit. Donor inventory and recipient requests are scoped to organization ID. Transfer reads require a participating organization or a support role. Opaque QR references use the same authorization as transfer detail views.

Login uses Argon2, a bounded in-process attempt window and signed, expiring JWTs. The JWT is stored in an HttpOnly cookie and backed by revocable database sessions. Mutations require a session-bound CSRF header and validate browser origin. Non-demo cookies require HTTPS and an environment secret. Demo passwords are for local synthetic use.

Pydantic input models reject unknown fields. SQLAlchemy binds query values. Image uploads validate format and dimensions, use generated filenames outside the web root and retain a SHA-256 of original bytes. OCR runs as a bounded subprocess. Image reads validate the stored digest, then re-encode a safe preview.

Inventory and transfer state transitions use a database writer lock. Eligibility is recomputed before authorization, reservation and dispatch. Quantity constraints are verified again with current data. Human approval is separated from proposal submission. The event trail records business changes in the same transaction.

The prototype uses local process-level rate limiting and a single writer lock. Deployment assessment, public exposure, infrastructure hardening and independent clinical or regulatory review are outside the verified scope.
