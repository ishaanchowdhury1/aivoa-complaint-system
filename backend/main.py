"""
main.py
-------
The FastAPI backend. It exposes 4 endpoints the React frontend calls:

  POST /api/process   -> run the agent on pasted text (+ current form for corrections)
  POST /api/upload    -> read a PDF/TXT file, extract text, run the agent
  POST /api/commit    -> save the final complaint into the database
  GET  /api/complaints-> list committed complaints (proof it saved)

Run it with:  uvicorn main:app --reload
"""
import io
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader

from agent import run_agent
from database import SessionLocal, Complaint, init_db

app = FastAPI(title="AIVOA Complaint API")

# Let the React dev server (a different port) talk to this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/api/process")
def process(req: ProcessRequest):
    """Pasted text (a new complaint or a correction) -> agent -> structured result."""
    return run_agent(req.text, req.current_form)


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    """Uploaded PDF/TXT -> plain text -> agent. (Simple extraction, not full OCR.)"""
    content = await file.read()
    if file.filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        text = "".join((page.extract_text() or "") for page in reader.pages)
    else:
        text = content.decode("utf-8", errors="ignore")
    return run_agent(text, {})


@app.post("/api/commit")
def commit(req: CommitRequest):
    """Save the reviewed complaint into the QMS ledger (database)."""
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
