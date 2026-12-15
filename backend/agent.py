r"""
agent.py
--------
The AI part of the app: a LangGraph state machine that reads a complaint, fills
the form fields and drafts a risk assessment using a Groq-hosted LLM.

The graph has this shape:

    classify_intent
        |  is this a NEW complaint or a CORRECTION to the existing form?
        |
   +----+---------------------+
   | new                      | correction
   v                          v
 extract_complaint       apply_correction
   \                          /
    \                        /
     +---> is_complete? <---+
           /            \
     incomplete       complete
         /                \
  write_missing_info   check_duplicates
        |                  |
       END             assess_risk
                           |
                     write_reply_new
                           |
                          END

Each box is a node (a Python function). LangGraph passes a shared state dict
between the nodes.

The LLM is asked for JSON. If it returns something that is not valid JSON, the
affected fields stay empty and the agent asks the user for the missing details.
"""
import os
import re
import json
from typing import TypedDict, Optional

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, END

from database import SessionLocal, Complaint

load_dotenv()

# Groq retires models from time to time (gemma2-9b-it was shut down in Oct 2025).
# Set GROQ_MODEL in .env to switch models without editing code.
MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
llm = ChatGroq(model=MODEL_NAME, temperature=0)   # reads GROQ_API_KEY from env


# ---------- the fields we care about (matches the UI form) ----------
EMPTY_FORM = {
    "complaint_source": "",
    "customer_name": "",
    "product_name": "",
    "product_strength": "",
    "batch_number": "",
    "affected_quantity": "",
    "manufacturing_date": "",
    "expiry_date": "",
    "complaint_category": "",
    "complaint_description": "",
}


# ---------- helper: ask the LLM and safely read JSON back ----------
def _call_json(system_prompt: str, user_prompt: str) -> dict:
    """
    Small models sometimes wrap JSON in extra text or code fences, so we grab the
    first {...} block with a regex and parse it. If parsing fails we return {}.
    """
    resp = llm.invoke([("system", system_prompt), ("human", user_prompt)])
    text = resp.content
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group())
    except json.JSONDecodeError:
        return {}


# ---------- shared state passed between nodes ----------
class ComplaintState(TypedDict):
    user_input: str
    current_form: dict
    intent: str
    form_data: dict
    risk: Optional[dict]
    reply: str
    duplicate_warning: str


# ---------- NODE 1: decide new vs correction ----------
def classify_intent(state: ComplaintState) -> dict:
    form = state.get("current_form") or {}
    has_data = any(v for v in form.values())
    if not has_data:
        return {"intent": "new"}

    system = (
        "You decide if a user's message is a brand NEW complaint or a CORRECTION "
        "to an existing complaint already captured in the form. "
        'Reply ONLY as JSON: {"intent": "new"} or {"intent": "correction"}.'
    )
    user = f"Existing form: {json.dumps(form)}\n\nUser message: {state['user_input']}"
    result = _call_json(system, user)
    intent = result.get("intent", "new")
    return {"intent": intent if intent in ("new", "correction") else "new"}


# ---------- NODE 2a: extract a fresh complaint ----------
def extract_complaint(state: ComplaintState) -> dict:
    system = (
        "You are a pharmaceutical QMS assistant. Extract structured complaint data "
        "from the text. Return ONLY a JSON object with exactly these keys: "
        "complaint_source, customer_name, product_name, product_strength, "
        "batch_number, affected_quantity, manufacturing_date, expiry_date, "
        "complaint_category, complaint_description. "
        "complaint_source is a short label like 'Email' or 'Pharmacy'. "
        "complaint_category is a short label like 'Product Defect - Discoloration'. "
        "complaint_description is a one or two sentence summary. "
        "If a field is not present in the text, use an empty string."
    )
    data = _call_json(system, state["user_input"])
    form = {**EMPTY_FORM, **{k: str(v) for k, v in data.items() if k in EMPTY_FORM}}
    return {"form_data": form}


# ---------- NODE 2b: apply a correction to the existing form ----------
def apply_correction(state: ComplaintState) -> dict:
    system = (
        "You update a pharmaceutical complaint form. Given the current form (JSON) "
        "and a correction message, return ONLY the fields that should change, as a "
        "JSON object using the same field keys. Do not include unchanged fields."
    )
    user = (
        f"Current form: {json.dumps(state['current_form'])}\n\n"
        f"Correction message: {state['user_input']}"
    )
    changes = _call_json(system, user)
    merged = dict(state["current_form"])
    for k, v in changes.items():
        if k in merged:
            merged[k] = str(v)
    return {"form_data": merged}

# ---------- CONDITION: check completeness ----------
def check_completeness(state: ComplaintState) -> str:
    f = state.get("form_data", {})
    if not f.get("batch_number") or not f.get("product_name"):
        return "incomplete"
    return "complete"

# ---------- NODE: duplicate checking ----------
def check_duplicates(state: ComplaintState) -> dict:
    batch = state["form_data"].get("batch_number", "")
    if batch:
        db = SessionLocal()
        try:
            exists = db.query(Complaint).filter(Complaint.batch_number == batch).first()
            if exists:
                return {"duplicate_warning": f"⚠️ Duplicate detected! A complaint for Batch '{batch}' was already logged on {exists.created_at.strftime('%Y-%m-%d')}."}
        finally:
            db.close()
    return {"duplicate_warning": ""}

# ---------- NODE 3: risk assessment (only for complete complaints) ----------
def assess_risk(state: ComplaintState) -> dict:
    system = (
        "You are a pharmaceutical QA risk assessor. Based on the complaint JSON, "
        "return ONLY a JSON object with keys: "
        "severity (one of 'Minor', 'Major', 'Critical'), "
        "suggested_next_action (a short action e.g. "
        "'Route to QA Investigation & Issue Replacement'), "
        "initial_risk_assessment (one or two sentences on likely root cause and risk), "
        "root_cause_recommendation (hypothesis for the root cause), and "
        "capa_recommendation (suggested Corrective and Preventive Action)."
    )
    data = _call_json(system, json.dumps(state["form_data"]))
    risk = {
        "severity": str(data.get("severity", "Major")),
        "suggested_next_action": str(
            data.get("suggested_next_action", "Route to QA Investigation")
        ),
        "initial_risk_assessment": str(data.get("initial_risk_assessment", "")),
        "root_cause_recommendation": str(data.get("root_cause_recommendation", "")),
        "capa_recommendation": str(data.get("capa_recommendation", "")),
        "duplicate_warning": state.get("duplicate_warning", ""),
    }
    return {"risk": risk}


# ---------- NODE 4a: write the missing info reply ----------
def write_missing_info(state: ComplaintState) -> dict:
    f = state.get("form_data", {})
    missing = []
    if not f.get("product_name"): missing.append("Product Name")
    if not f.get("batch_number"): missing.append("Batch / Lot Number")
    
    return {"reply": f"Please provide the following missing information so I can run the risk assessment: {', '.join(missing)}."}


# ---------- NODE 4b: write the copilot's chat reply ----------
def write_reply_new(state: ComplaintState) -> dict:
    return {"reply": (
        "Complaint parsed successfully. I've extracted the product details, "
        "mapped the batch information, and generated an initial risk assessment."
    )}


# ---------- build & compile the graph ----------
def _route(state: ComplaintState) -> str:
    return state["intent"]


def build_graph():
    g = StateGraph(ComplaintState)
    g.add_node("classify_intent", classify_intent)
    g.add_node("extract_complaint", extract_complaint)
    g.add_node("apply_correction", apply_correction)
    g.add_node("check_duplicates", check_duplicates)
    g.add_node("assess_risk", assess_risk)
    g.add_node("write_reply_new", write_reply_new)
    g.add_node("write_missing_info", write_missing_info)

    g.set_entry_point("classify_intent")
    g.add_conditional_edges(
        "classify_intent",
        _route,
        {"new": "extract_complaint", "correction": "apply_correction"},
    )
    
    g.add_conditional_edges("extract_complaint", check_completeness, {"incomplete": "write_missing_info", "complete": "check_duplicates"})
    g.add_conditional_edges("apply_correction", check_completeness, {"incomplete": "write_missing_info", "complete": "check_duplicates"})

    g.add_edge("check_duplicates", "assess_risk")
    g.add_edge("assess_risk", "write_reply_new")
    
    g.add_edge("write_missing_info", END)
    g.add_edge("write_reply_new", END)
    
    return g.compile()


graph = build_graph()


def run_agent(user_input: str, current_form: Optional[dict] = None) -> dict:
    """Entry point called by the API. Runs the whole graph once."""
    result = graph.invoke(
        {"user_input": user_input, "current_form": current_form or {}}
    )
    return {
        "intent": result.get("intent", "new"),
        "form_data": result.get("form_data", current_form or {}),
        "risk": result.get("risk"),      # None if incomplete -> UI keeps old risk or null
        "reply": result.get("reply", ""),
    }
