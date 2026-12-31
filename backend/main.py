"""
main.py
-------
The FastAPI backend. It exposes these endpoints for the React frontend:

  POST /api/process    -> run the agent on pasted text (+ current form for corrections)
  POST /api/upload     -> read a PDF/TXT file, extract text, run the agent
  POST /api/commit     -> save the reviewed complaint into the database
  GET  /api/complaints -> list committed complaints

Run it with:  uvicorn main:app --reload
"""
import io
import logging
import os

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader

from agent import get_mode, run_agent
from database import SessionLocal, Complaint, init_db

logger = logging.getLogger("aivoa")

MAX_UPLOAD_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_TEXT_CHARS = 30_000              # keeps prompts a reasonable size

app = FastAPI(title="AIVOA Complaint API")

# Allowed browser origins. Set CORS_ORIGINS in .env (comma-separated) to change them.
_default_origins = "http://localhost:5173,http://127.0.0.1:5173"
origins = [o.strip() for o in os.getenv("CORS_ORIGINS", _default_origins).split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()  # create the table on startup


class ProcessRequest(BaseModel):
    text: str
    current_form: dict = {}


class CommitRequest(BaseModel):
    form_data: dict
    risk: dict = {}


def _run_agent_safely(text: str, current_form: dict) -> dict:
    """Run the agent and turn AI-service failures into clear HTTP errors."""
    try:
        return run_agent(text, current_form)
    except Exception as exc:  # the Groq client raises several different error types
        logger.exception("Agent run failed")
        names = {cls.__name__ for cls in type(exc).__mro__}
        if names & {"AuthenticationError", "PermissionDeniedError"}:
            raise HTTPException(502, "The AI service rejected the API key. Check GROQ_API_KEY in backend/.env.")
        if "RateLimitError" in names:
            raise HTTPException(429, "The AI service rate limit was reached. Wait a moment and try again.")
        if names & {"APIConnectionError", "APITimeoutError"}:
            raise HTTPException(503, "Could not reach the AI service. Check your internet connection and try again.")
        if "NotFoundError" in names:
            raise HTTPException(502, "The AI model is not available. Set GROQ_MODEL in backend/.env to a current Groq model.")
        raise HTTPException(500, "The AI service returned an error. Check the backend logs for details.")


@app.get("/")
def health():
    return {"status": "ok", "mode": get_mode()}


@app.post("/api/process")
def process(req: ProcessRequest):
    """Pasted text (a new complaint or a correction) -> agent -> structured result."""
    text = req.text.strip()
    if not text:
        raise HTTPException(400, "Please enter some text.")
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(413, f"Text is too long (limit {MAX_TEXT_CHARS} characters).")
    return _run_agent_safely(text, req.current_form)


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    """Uploaded PDF/TXT -> plain text -> agent. (Plain text extraction only, no OCR.)"""
    name = (file.filename or "").lower()
    if not name.endswith((".pdf", ".txt")):
        raise HTTPException(400, "Please upload a .pdf or .txt file.")

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is too large (limit 5 MB).")

    if name.endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(content))
            text = "".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            raise HTTPException(400, "Could not read this PDF. It may be corrupted or password-protected.")
    else:
        text = content.decode("utf-8", errors="ignore")

    text = text.strip()
    if not text:
        raise HTTPException(400, "No text found in the file. Scanned PDFs are not supported (no OCR).")
    return _run_agent_safely(text[:MAX_TEXT_CHARS], {})


@app.post("/api/commit")
def commit(req: CommitRequest):
    """Save the reviewed complaint into the database."""
    if not str(req.form_data.get("product_name", "")).strip() or not str(req.form_data.get("batch_number", "")).strip():
        raise HTTPException(400, "Product name and batch number are required before committing.")

    db = SessionLocal()
    try:
        c = Complaint(
            complaint_source=req.form_data.get("complaint_source", ""),
            customer_name=req.form_data.get("customer_name", ""),
            product_name=req.form_data.get("product_name", ""),
            product_strength=req.form_data.get("product_strength", ""),
            batch_number=req.form_data.get("batch_number", ""),
            affected_quantity=req.form_data.get("affected_quantity", ""),
            manufacturing_date=req.form_data.get("manufacturing_date", ""),
            expiry_date=req.form_data.get("expiry_date", ""),
            complaint_category=req.form_data.get("complaint_category", ""),
            complaint_description=req.form_data.get("complaint_description", ""),
            severity=req.risk.get("severity", ""),
            suggested_next_action=req.risk.get("suggested_next_action", ""),
            initial_risk_assessment=req.risk.get("initial_risk_assessment", ""),
            root_cause_recommendation=req.risk.get("root_cause_recommendation", ""),
            capa_recommendation=req.risk.get("capa_recommendation", ""),
        )
        db.add(c)
        db.commit()
        db.refresh(c)
        return {"id": c.id, "status": "committed"}
    finally:
        db.close()


@app.get("/api/complaints")
def list_complaints():
    db = SessionLocal()
    try:
        rows = db.query(Complaint).order_by(Complaint.id.desc()).all()
        return [
            {
                "id": r.id,
                "product_name": r.product_name,
                "batch_number": r.batch_number,
                "severity": r.severity,
                "created_at": str(r.created_at),
            }
            for r in rows
        ]
    finally:
        db.close()
