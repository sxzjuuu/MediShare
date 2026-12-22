# Known limitations

- OCR research uses six generated English labels. Other languages, damaged packaging, reflective surfaces and heavily curved labels need representative evaluation.
- Tesseract preprocesses rotated images when the operator chooses rotation. Automatic deskew and cropping controls remain pending.
- An EXCEPTION retains the dispatched quantity and outstanding demand for review. Reconciliation, replacement and partial receipt resolution remain pending.
- The organization review workflow models an administrative decision. It has no external licensure, recall, transport-condition or quality data integration.
- Expiry notifications are refreshed manually. Auditing uses an unanchored hash chain and an isolated in-memory comparison. The API benchmark covers serial in-process liveness checks. A production load model, external audit anchors and blockchain integration remain pending.
- PostgreSQL behavior, production HTTPS deployment and load capacity remain unverified. SQLite serializes writes to preserve prototype consistency.
- Advanced CSV import, scheduled notifications, external messaging, payment services and deployment are outside the implemented review scope.
- The visual review uses Chromium at the documented desktop, laptop, tablet and mobile widths. Narrow data tables scroll within their own region. Native device browsers and assistive technology combinations need separate verification.
- Startup reports occupied ports and locked dependencies. An unrelated listener and concurrent setup were tested directly. The original Lightning CSS EPERM was not reproduced on the review host after the changes.
