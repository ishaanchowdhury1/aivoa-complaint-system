# AIVOA - AI-Powered Customer Complaint Management System

An AI complaint-intake tool for pharmaceutical (API & FDF) Quality Management.
Paste a complaint email or upload a PDF -> a LangGraph agent (Groq gemma2-9b-it)
extracts structured fields, generates a risk assessment, fills the form, and you
commit the record to the QMS ledger (database).

## Tech stack (matches the assignment)
- Frontend: React + Vite + Redux Toolkit
- Backend: Python + FastAPI
- AI agent: LangGraph
- LLM: Groq `gemma2-9b-it`
- Database: PostgreSQL (SQLAlchemy) — falls back to SQLite for zero-setup dev
- Font: Google Inter

---

## 1) Get a free Groq API key
1. Go to https://console.groq.com and sign in.
2. API Keys -> Create API Key -> copy it.

## 2) Run the backend
```bash
cd backend
python -m venv venv
# Windows:  venv\Scripts\activate
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt

copy .env.example .env      # Windows   (Mac/Linux: cp .env.example .env)
# open .env and paste your GROQ_API_KEY

uvicorn main:app --reload
```
Backend runs at http://localhost:8000  (test: open http://localhost:8000/docs)

### Using Postgres (required for the mandatory stack)
The code already supports it — just set this in `.env`:
```
DATABASE_URL=postgresql://postgres:YOURPASSWORD@localhost:5432/aivoa
```
Quickest Postgres via Docker:
```bash
docker run --name aivoa-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=aivoa -p 5432:5432 -d postgres
```
(If you leave DATABASE_URL blank, it uses a local SQLite file so you can demo instantly.)

## 3) Run the frontend
```bash
cd frontend
npm install
npm run dev
```
Open the URL it prints (usually http://localhost:5173).

---

## How to demo
1. Paste this into the copilot chat (right panel) and press Enter:
   > Apollo Pharmacy reported discolored capsules in Amoxicillin Capsules 500 mg.
   > Batch number AMX240602. Manufacturing date March 2026. Expiry date February 2028.
   > Please log this complaint.
   The form on the left fills in and a risk assessment appears.
2. Send a correction:
   > ah sorry the batch number is BMX240602 and affected quantity is 48 capsules
   The Batch and Quantity fields update.
3. Try the 📎 upload button with `backend/sample_complaints/complaint_email.txt`
   (or make your own PDF).
4. Click **Commit to QMS Ledger** — check it saved at
   http://localhost:8000/api/complaints

## How it works (the flow to explain in your interview)
Frontend (Redux) -> POST /api/process -> LangGraph agent:
`classify_intent` (new vs correction) -> `extract_complaint` OR `apply_correction`
-> `assess_risk` -> `write_reply` -> returns JSON -> Redux updates the form.
Commit -> POST /api/commit -> SQLAlchemy saves a row.
