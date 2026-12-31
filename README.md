# AIVOA: Customer Complaint Intake (Prototype)

[![CI](https://github.com/ishaanchowdhury1/aivoa-complaint-system/actions/workflows/ci.yml/badge.svg)](https://github.com/ishaanchowdhury1/aivoa-complaint-system/actions/workflows/ci.yml)

A full-stack prototype for pharmaceutical quality teams. Paste a complaint email or upload a PDF, and an AI agent fills a structured complaint form and drafts a risk assessment. A reviewer checks the result and commits the record to a database.

This is a portfolio project. The risk assessment is written by an LLM and is a **suggestion for a human QA reviewer**, not a validated quality decision.

## What It Does

1. Extracts structured fields (product, batch, quantity, dates, category, description) from pasted text or an uploaded PDF or TXT file.
2. Treats a follow-up message as a **correction** when a form already exists, and changes only the fields mentioned.
3. Asks for the missing product name or batch number before running a risk assessment.
4. Warns when a complaint for the same batch number was already committed.
5. Drafts a severity, suggested next action, root-cause hypothesis and CAPA suggestion.
6. Saves the reviewed record to a database.

## Tech Stack

| Layer | Tools |
|---|---|
| Frontend | React, Vite, Redux Toolkit, Axios |
| Backend | Python, FastAPI |
| Agent | LangGraph |
| LLM | Groq, default model openai/gpt-oss-120b (change it with GROQ_MODEL in backend/.env) |
| Database | SQLAlchemy, SQLite by default, PostgreSQL through `DATABASE_URL` |

## How the Agent Works

```
classify_intent
   |-- new --------> extract_complaint --.
   '-- correction -> apply_correction ---+--> complete? 
                                              |-- no  -> ask for missing fields -> END
                                              '-- yes -> check_duplicates -> assess_risk -> reply -> END
```

Each box is a Python function that reads and updates a shared state. The LLM is asked for JSON, and the code reads the first JSON object in the reply. If the reply has no valid JSON, the fields stay empty and the agent asks the user for the missing information.

## Run It

You need a free Groq API key from https://console.groq.com/home.

**Backend**

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate    Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # Windows: copy .env.example .env
# open .env and set GROQ_API_KEY
uvicorn main:app --reload
```

The API runs at http://localhost:8000 (interactive docs at `/docs`).

For PostgreSQL, set `DATABASE_URL` in `.env`, for example `postgresql://user:password@localhost:5432/aivoa`. If it is empty, a local SQLite file is used.

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (usually http://localhost:5173).

## Try It

Paste this into the chat panel:

> Apollo Pharmacy reported discolored capsules in Amoxicillin Capsules 500 mg. Batch number AMX240602. Manufacturing date March 2026. Expiry date February 2028. Please log this complaint.

The form fills and a risk assessment appears. Then send a correction:

> Sorry, the batch number is BMX240602 and the affected quantity is 48 capsules.

You can also upload `backend/sample_complaints/complaint_email.txt`. Click **Commit** to save, and open http://localhost:8000/api/complaints to see the saved records.

## API

| Endpoint | Purpose |
|---|---|
| `POST /api/process` | Run the agent on text, plus the current form for corrections |
| `POST /api/upload` | Extract text from a PDF or TXT file and run the agent |
| `POST /api/commit` | Save the reviewed complaint |
| `GET /api/complaints` | List saved complaints |

## Limitations

- Risk assessments come from an LLM and have not been checked by a quality professional.
- PDF reading is plain text extraction. Scanned PDFs are not supported (no OCR).
- The duplicate check compares batch numbers only.
- There is no login. CORS is limited to localhost by default (change it with CORS_ORIGINS), but the app is still not ready for real complaint data.
- The frontend calls the API at `http://localhost:8000`, which is set in `frontend/src/api.js`.
- There are no automated tests yet.

## Author

Ishaan Chowdhury · [@ishaanchowdhury1](https://github.com/ishaanchowdhury1)
