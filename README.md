# MediShare: Medicine Redistribution & Expiry Prevention

MediShare is a local research prototype for expiry-aware medicine inventory, controlled redistribution and traceability. It implements the workflow proposed in [A Survey of Medicine Redistribution, Expiry Monitoring, and Traceability](<A Survey of Medicine Redistribution, Expiry Monitoring, and Traceability.pdf>). The project is from the Department of Computer Science and Engineering at KGiSL Institute of Technology, Coimbatore.

The default workspace contains fictional organizations and synthetic data. Transfers represent simulated handovers. OCR reads visible label text. Eligibility expresses the configured workflow rules, and every transfer requires a separate human approval. This prototype is for research and demonstration with synthetic data.

## Run on Windows

Use Python 3.12 and Node.js 22 or later. From the repository root, one command starts the local review workspace.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Startup checks the pinned runtime and installed frontend packages, including the Lightning CSS native module. It installs dependencies only when needed, applies migrations, and seeds the demo when the database has no users. The first installation needs network access. The application and experiments run locally. The execution-policy option applies only to that PowerShell process.

A second invocation reports the existing healthy instance. If a service port belongs to another process, startup reports the PID and exits. Close the intended service from its own terminal when a dependency is locked, then rerun startup. npm diagnostics are saved to `storage/npm-install.log`. Press Ctrl+C in the original startup terminal to stop the services it launched.

Use the same command with `setup.ps1` to prepare dependencies without launching services. Use `-SkipSeed` with either script for a database that should never receive demo records.

| Service | URL |
| --- | --- |
| Application | http://localhost:5173 |
| API health | http://localhost:8000/health |
| API readiness | http://localhost:8000/ready |
| Swagger UI | http://localhost:8000/docs |

Use `.\scripts\doctor.ps1` to check dependencies, schema, scanner and server health. Run `.\scripts\test.ps1` for backend tests, frontend unit tests and a production frontend build. Browser tests use their own database and ports. Run `npx playwright install chromium` from `frontend` first, or set `MEDISHARE_BROWSER_PATH` to a local Chromium executable. Then run `.\scripts\test.ps1 -Browser`.

Run `npm run review` from `frontend` to capture the role workspaces and responsive views using the disposable browser database. Run `python scripts/review-sheets.py` from the repository root with the backend Python environment to build the offline screenshot index and contact sheets. [Screenshot index](review/screenshots/index.html)

### Demo accounts

All four accounts use `MediShareDemo!2026` by default. Demo login selections are available only in demo mode. Set `MEDISHARE_DEMO_PASSWORD` before initial seeding to use another password and enter it manually.

| Role | Email |
| --- | --- |
| Platform admin | `admin@medishare.test` |
| Donor | `donor@medishare.test` |
| Recipient | `recipient@medishare.test` |
| Verifier | `verifier@medishare.test` |

Use a separate browser context for each role when demonstrating handoffs, or use the account menu to sign out and switch users.

### OCR

Install Tesseract with English trained data on your platform. Add the executable to PATH or set `TESSERACT_CMD` in `.env` to its full path. On the current Windows review workspace, the portable binary is available under `.tooling/tesseract/tesseract.exe`. Verify the binary with `tesseract --version` and `tesseract --list-langs`. Manual entry continues to work when the binary is unavailable. [Upstream Tesseract installation guide](https://tesseract-ocr.github.io/tessdoc/Installation.html)

Upload `research/fixtures/label-01.png` in Smart Scanner for a reproducible extraction.

### Environment and data

Copy `.env.example` to `.env` for local overrides. `MEDISHARE_DB` defaults to `storage/medishare-demo.db` relative to the repository. `MEDISHARE_ORIGIN` defaults to `http://localhost:5173`. Browser sessions in demo mode use HTTP on localhost. In a non-demo configuration, set a unique `MEDISHARE_SECRET` of at least 32 characters and use HTTPS for secure cookies. Default demonstration account seeding is disabled outside demo mode.

Run `.\scripts\seed.ps1` to seed an initialized database that has no users. `.\scripts\reset-demo.ps1` asks for confirmation and recreates only the default local demo database after the backend has stopped. It preserves stored image files. `.\scripts\seed.ps1 -Clock YYYY-MM-DD` fixes the seed reference date for fixture creation. Runtime checks still use the current UTC date.

Built-in demo profiles use fictional organizations with Indian locations. The review workspace enriched the eight original placeholder profiles in place. The update matched the original seed audit records and untouched profile fields, retained organization IDs and verification states, and skipped authored profiles. Inventory, transfers and prior experiments stayed in the existing database.

### Manual fallback

From the repository root on Linux or macOS:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt
cd backend
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --host localhost --port 8000
```

In a second terminal, change to `frontend` and run `npm ci` followed by `npm run dev`. On Windows, use `py -3.12 -m venv .venv` and invoke the venv Python directly if activation is restricted. The frontend proxy defaults to the local API on port 8000.

## Research and architecture

From `backend` with an activated environment, run `python -m app.research all`. Output is written to `research/results` as CSV and JSON. The Matplotlib allocation figure is in `research/figures`. The admin Research Laboratory runs the same experiments and persists the results in the database. See the [research methodology](docs/RESEARCH_METHODOLOGY.md) and [review guide](docs/REVIEW_GUIDE.md).

| Location | Responsibility |
| --- | --- |
| `backend/app` | FastAPI, security, inventory, OCR, eligibility, allocation, transfers, audit and research |
| `backend/alembic` | Versioned database schema |
| `backend/tests` | Unit, API integration and defensive security tests |
| `frontend/src` | React 19, TypeScript, Vite, Tailwind, TanStack Query, React Router, Recharts and accessible controls |
| `frontend/tests` | Playwright workflow tests |
| `frontend/review` | Playwright route, responsive layout and screenshot verification |
| `research` | Ground truth, generated label fixtures, measured results and figures |
| `scripts` | Native Windows setup, startup, testing, diagnostics and demo data |
| `docs` | Architecture, data model, algorithms, verification evidence and limitations |

The backend uses Python 3.12, FastAPI, SQLAlchemy 2, Alembic, SQLite, JWT, Argon2, OpenCV, Pillow and native Tesseract. See [architecture](docs/ARCHITECTURE.md), [database](docs/DATABASE.md), [API](docs/API.md), [test evidence](docs/TESTING.md) and [known limitations](docs/KNOWN_LIMITATIONS.md).

## Project team

Project guide — Jaya Pratibha R

Sanjayganesh S, Sibi M, Saajahan A T and Vikranth S
