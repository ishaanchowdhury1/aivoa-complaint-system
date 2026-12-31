# AIVOA: Customer Complaint Intake (Prototype)

Pharma complaint intake prototype: a LangGraph agent turns complaint emails or PDFs into a structured form and an LLM risk suggestion for human review.

[![CI](https://github.com/ishaanchowdhury1/aivoa-complaint-system/actions/workflows/ci.yml/badge.svg)](https://github.com/ishaanchowdhury1/aivoa-complaint-system/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Live demo:** https://aivoa-complaint-system-omega-black.vercel.app (runs in scripted demo mode with fake sample data — no API key or AI model is called; the first request after idle can take 30 to 60 seconds while the Render free-tier backend wakes up).

> **Honest note:** Any risk assessment shown by this app is an **LLM suggestion for a human QA reviewer**, not a validated quality decision. When the model returns invalid or incomplete output, the app refuses to invent a severity and displays **Risk assessment unavailable, assess manually**.

## Screenshots (Demo Mode)

Captured directly from the running app in scripted demo mode (no API key, no AI model called).

### 1. Sample complaint extracted + risk suggestion
![Filled complaint form and risk panel after submitting the sample complaint](docs/01-sample-complaint.png)

### 2. Follow-up correction applied (only changed fields update)
![Correction applied updating batch number to BMX240602 and quantity to 48 capsules](docs/02-correction-applied.png)

### 3. Assessment unavailable (no invented severity)
![Risk assessment unavailable state asking a human reviewer to assess manually](docs/03-assessment-unavailable.png)

## What It Does

1. Extracts structured fields (source, customer, product, strength, batch, quantity, dates, category, description) from pasted text or an uploaded `.pdf` / `.txt` file.
2. Treats follow-up messages as **corrections** when a form already has data, updating only the fields mentioned.
3. Checks completeness before risk assessment and asks for missing product name or batch number.
4. Checks committed complaints in SQLAlchemy for duplicates: case-insensitive match on **batch number and product name**, plus a separate warning when the **same batch number appears under a different product**.
5. Validates LLM risk output with Pydantic (`severity` must be exactly `Minor`, `Major`, or `Critical`, and all required fields must be non-empty). Invalid or missing output returns `status: "unavailable"` with no fabricated severity.
6. Wraps untrusted complaint text and form JSON in `<complaint_data>...</complaint_data>` delimiters, strips injected tags, and instructs the model to treat tagged content strictly as data.
7. Saves reviewed records to SQLite (default) or PostgreSQL via `DATABASE_URL`.

## Try It in 1 Minute

### Option A: Docker Compose (demo mode, no API key needed)

```bash
docker compose up --build
```

Open http://localhost:5173. Because `GROQ_API_KEY` is empty by default, the app starts in **scripted demo mode** with a visible banner (`Scripted demo, no AI model is used. Add GROQ_API_KEY for live mode.`). Data is stored in a named Docker volume (`aivoa_data`).

To run Docker Compose in **live mode** with a free key from https://console.groq.com/home:

```bash
GROQ_API_KEY=your_groq_api_key docker compose up --build
```

> **Note:** Both Docker images and the `docker compose` stack are built and smoke-tested in CI (checking `http://localhost:8000/` returns `{"status": "ok", "mode": "demo"}` and the frontend responds on `http://localhost:5173/`).

### Option B: Run Manually

**Backend**

```bash
cd backend
python3.12 -m venv venv
# Windows: venv\Scripts\activate    Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # Windows: copy .env.example .env
# Leave GROQ_API_KEY blank (or set DEMO_MODE=1) for scripted demo mode,
# or set GROQ_API_KEY for live mode (key from https://console.groq.com/home).
uvicorn main:app --reload
```

API runs at http://localhost:8000 (interactive docs at http://localhost:8000/docs).

**Frontend**

```bash
cd frontend
npm install
cp .env.example .env     # Optional; defaults to http://localhost:8000
npm run dev
```

Open http://localhost:5173.

### Sample Inputs to Try

1. Paste the contents of [`backend/sample_complaints/complaint_email.txt`](backend/sample_complaints/complaint_email.txt) (or upload the file) to fill the form for `Amoxicillin Capsules`, batch `AMX240602`.
2. Send this correction:
   > Sorry, the batch number is BMX240602 and the affected quantity is 48 capsules.
3. Click **Commit to QMS Ledger** and inspect http://localhost:8000/api/complaints.
4. To see the **Risk assessment unavailable, assess manually** state in demo mode: reload the page, enter a different product/batch (for example `Ibuprofen Tablets` / `IBU99001`), and submit `Sorry, please re-run the risk assessment.`

## Architecture

```mermaid
flowchart TD
    A[User text / PDF / TXT] --> B[classify_intent]
    B -->|new| C[extract_complaint]
    B -->|correction| D[apply_correction]
    C --> E{check_completeness}
    D --> E
    E -->|incomplete| F[write_missing_info]
    F --> END1((END))
    E -->|complete| G[check_duplicates]
    G --> H[assess_risk + Pydantic check]
    H --> I[write_reply_new]
    I --> END2((END))
```

In live mode the nodes call `ChatGroq` (`GROQ_MODEL`, default `openai/gpt-oss-120b`). When `GROQ_API_KEY` is empty or `DEMO_MODE=1`, a scripted `DemoLLM` replaces the model and the API includes `"mode": "demo"` in responses.

## Tech Stack

| Layer | Tools |
|---|---|
| Frontend | React 18, Vite 5, Redux Toolkit, Axios |
| Backend | Python 3.11/3.12, FastAPI, Pydantic, pypdf |
| Agent | LangGraph |
| LLM | Groq (`langchain-groq`), or scripted `DemoLLM` without a key |
| Database | SQLAlchemy (SQLite by default, PostgreSQL via `DATABASE_URL`) |
| CI | GitHub Actions (Python 3.11 & 3.12 pytest, Node 20 frontend test & build, Docker Compose build & smoke test) |

## API

| Endpoint | Purpose |
|---|---|
| `GET /` | Health check and active mode (`demo` or `live`) |
| `POST /api/process` | Run the agent on pasted text (+ `current_form` for corrections) |
| `POST /api/upload` | Extract plain text from a `.pdf` or `.txt` file (5 MB limit) and run the agent |
| `POST /api/commit` | Save the reviewed complaint (requires product name and batch number) |
| `GET /api/complaints` | List committed complaints |

AI service errors are mapped to clear HTTP statuses: `429` (rate limit), `502` (auth, permission, or missing model), and `503` (connection or timeout).

## Running Tests

All automated tests run completely offline with no API key required:

```bash
# Backend (46 tests passing)
cd backend
pytest -v

# Frontend (2 tests passing)
cd frontend
npm test
npm run build
```

Measured results:
- **Backend (`pytest`)**: **46 passed** (unit, duplicate check with in-memory SQLite, prompt-injection delimiter tests, full graph end-to-end, FastAPI validation/error-mapping tests, and demo mode tests).
- **Frontend (`node --test`)**: **2 passed** (`VITE_API_URL` default and override resolution).

## Configuration

| Variable | Where | Default | Purpose |
|---|---|---|---|
| `GROQ_API_KEY` | backend | *(empty)* | Groq API key; if empty, demo mode is active |
| `DEMO_MODE` | backend | `0` | Set to `1` to force scripted demo mode even when a key is set |
| `GROQ_MODEL` | backend | `openai/gpt-oss-120b` | Groq model name |
| `DATABASE_URL` | backend | `sqlite:///./aivoa.db` | SQLAlchemy database URL (e.g. PostgreSQL) |
| `CORS_ORIGINS` | backend | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed browser origins |
| `VITE_API_URL` | frontend | `http://localhost:8000` | Backend base URL used by the React app |

## Limitations

- **Risk assessments are not validated by a quality professional.** They are LLM-generated suggestions for human review (and scripted text in demo mode).
- **No OCR.** PDF reading is plain text extraction via `pypdf`; scanned or image-only PDFs are rejected with HTTP 400.
- **Simple duplicate check logic.** Duplicates are detected by case-insensitive exact string match on `batch_number` and `product_name`, with a warning for same-batch / different-product records. Fuzzy matching and typos are not handled.
- **No login or authentication.** CORS defaults to localhost, but the app has no user accounts, RBAC, or audit signing and must **not** be used with real complaint or patient data.
- **Live-mode quality was not measured.** Automated tests use a scripted `FakeLLM`, and screenshots use scripted demo mode; no benchmark against real Groq model outputs was run.
- **Free-tier public demo.** The hosted demo runs in scripted demo mode with fake sample data, uses an ephemeral SQLite file on Render's free tier (records reset on redeploy/restart), and may take 30 to 60 seconds to wake up after sitting idle.

## License

[MIT](LICENSE) — Copyright (c) 2026 Ishaan Chowdhury

## Author

Ishaan Chowdhury · [@ishaanchowdhury1](https://github.com/ishaanchowdhury1)
