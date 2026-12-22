# Implementation checklist

- [x] Inspect the project brief and workspace.
- [x] Extract survey text and inspect the workflow figures. Map the survey gaps in [requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md).
- [x] Apply Alembic migrations. Verify persistent demo data and all four logins through the live frontend proxy.
- [x] Verify manual intake, native OCR, preserved evidence, independent verification and dynamic eligibility.
- [x] Verify request creation, allocation preview, approval, reservation, dispatch and receipt. Check organization isolation, duplicate transition rejection and concurrent reservations.
- [x] Verify protected QR lookup, persisted notifications, expiry alerts, dashboard metrics and the live hash chain.
- [x] Execute all four research experiments. Save measured records in the demo workspace and export the datasets and allocation figure.
- [x] Run the Windows setup, startup and diagnostics. Verify reuse of an existing instance, safe port refusal and installation skipping. Pass 33 backend, 6 frontend and 5 browser workflow tests, static checks and the production build.
- [x] Redesign the sign-in experience and role workspaces. Surface saved allocation results and package-unit receipt totals. Enrich only untouched built-in organization profiles.
- [x] Capture and inspect desktop role routes, detail and interaction states, and responsive layouts. Complete the [review guide](docs/REVIEW_GUIDE.md) and [test evidence](docs/TESTING.md).

## Remaining scope

- [ ] Reconcile partial or disputed receipts after an exception.
- [ ] Validate representative real package images with authorized partners.
- [ ] Add automatic deskew, crop controls, scheduled notifications and optional imports.
- [ ] Validate PostgreSQL, production deployment and external audit anchoring.

See [known limitations](docs/KNOWN_LIMITATIONS.md) for the confirmed prototype boundary.
