# Verification evidence

The Windows run used Python 3.12.16, Node.js 24.18.0, npm 11.16.0 and native Tesseract 5.5.3 with English trained data. Playwright used the installed Chromium-based Chrome executable and a disposable SQLite database.

| Check | Observed result |
| --- | --- |
| Setup and initialization | Windows setup completed. The working runtime and frontend install were reused, including the Lightning CSS native module. Alembic is at revision 0001 with no pending schema operations. |
| Local startup | Frontend and backend readiness returned HTTP 200. Repeating startup detected the healthy pair and reused its listener PIDs. |
| Startup safeguards | The shared lifecycle lock rejected a second setup, and the port check rejected an unrelated temporary listener while leaving it running. |
| Persistent demo data | The live SQLite database contained 8 fictional organizations, 48 batches, 18 requests, 5 transfers and 4 saved experiments. SQLite reported integrity OK and no foreign-key issues. All four role dashboards authenticated through the live frontend proxy. |
| Backend tests | 33 passed, including receipt totals scoped by role and repeatable enrichment limited to untouched demo profiles. Starlette emitted its legacy HTTPX TestClient warning. |
| Backend static checks | Ruff lint and formatting checks passed. |
| Frontend unit tests | 6 passed in Vitest and React Testing Library. |
| Frontend type and unused-code checks | Passed. |
| Playwright | 5 passed, including actual native OCR and the four-role stock workflow. |
| Production frontend build | Passed. Vite emitted a bundle-size advisory and stripped two malformed annotation comments in a Zod dependency. |
| Dependencies | npm audit and pip-audit reported no known vulnerabilities for the checked dependency sets during this run. |
| Visual review | One Playwright route and responsive review passed. The gallery contains 137 captures and 20 contact sheets at 1440, 1280, 1024 and 390 CSS pixels. Narrow tables independently scroll and expose keyboard focus. |
| Contrast spot check | Sixteen rendered text and background pairs across sign-in, navigation, decision queue, status badges and tables measured between 5.61:1 and 13.63:1. |
| OCR | Real OCR integration passed on the fixture. An unavailable Tesseract executable returned a configuration error and manual intake remained available. |
| Live audit | All 99 events verified after the in-place demo profile enrichment. The four existing measured runs were retained. |

The backend suite exercises invalid uploads, streaming size limits, role and organization isolation, ineligible allocation rejection, record correction and OCR evidence preservation, stale policy checks, duplicate dispatch and receipt, concurrent reservations, reservation release, notifications, and audit and research persistence.

The browser suite covers login and role navigation, the four-role life cycle from donor intake to recipient receipt, exclusion of expired and unverified stock, real package OCR, and research results with audit verification. It launches the backend on port 8001 and frontend on 5174 so the demonstration database stays independent.

Use `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\test.ps1 -Browser` to rerun the suite on this Windows host. Preinstall Playwright Chromium or set `MEDISHARE_BROWSER_PATH` to a local Chromium-based browser.

Run `npm run review` separately from `frontend` for desktop navigation across all four roles, detail and form states, simulated network failure and retry, OCR and verification evidence, transfer lookup and QR download, research exports and responsive screenshots. The browser recorded pre-login 401 responses, the deliberate 503 error fixture and canceled requests during navigation. The visual run checks for unexpected HTTP failures, transport errors, uncaught exceptions and console errors. The [gallery](../review/screenshots/index.html) links the full screenshots, contact sheets and diagnostics.
