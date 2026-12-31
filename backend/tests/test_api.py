import io
import json

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

import agent
import main
from tests.conftest import FakeLLM
from tests.test_agent import VALID_EXTRACTION, VALID_RISK

client = TestClient(main.app)


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_health():
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "mode": "demo"}


def test_process_empty_text_returns_400():
    resp = client.post("/api/process", json={"text": "   "})
    assert resp.status_code == 400


def test_process_too_long_text_returns_413():
    resp = client.post("/api/process", json={"text": "a" * (main.MAX_TEXT_CHARS + 1)})
    assert resp.status_code == 413


def test_upload_wrong_file_type_returns_400():
    resp = client.post(
        "/api/upload",
        files={"file": ("report.docx", b"fake content", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_upload_over_5mb_returns_413():
    big = b"x" * (main.MAX_UPLOAD_BYTES + 1)
    resp = client.post(
        "/api/upload",
        files={"file": ("big.txt", big, "text/plain")},
    )
    assert resp.status_code == 413


def test_upload_empty_pdf_returns_400():
    resp = client.post(
        "/api/upload",
        files={"file": ("empty.pdf", _blank_pdf_bytes(), "application/pdf")},
    )
    assert resp.status_code == 400
    assert "no text found" in resp.json()["detail"].lower()


def test_upload_valid_txt_succeeds(monkeypatch):
    fake = FakeLLM([json.dumps(VALID_EXTRACTION), json.dumps(VALID_RISK)])
    monkeypatch.setattr(agent, "llm", fake)

    resp = client.post(
        "/api/upload",
        files={"file": ("complaint.txt", b"Apollo Pharmacy discolored capsules.", "text/plain")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["form_data"]["batch_number"] == "AMX240602"
    assert body["risk"]["status"] == "ok"


@pytest.mark.parametrize(
    "form_data",
    [
        {"product_name": "", "batch_number": "AMX240602"},
        {"product_name": "Amoxicillin Capsules", "batch_number": ""},
        {"product_name": "   ", "batch_number": "AMX240602"},
    ],
)
def test_commit_missing_required_fields_returns_400(form_data):
    resp = client.post("/api/commit", json={"form_data": form_data, "risk": {}})
    assert resp.status_code == 400


def test_commit_and_list_complaints():
    resp = client.post(
        "/api/commit",
        json={"form_data": dict(VALID_EXTRACTION), "risk": {**VALID_RISK, "status": "ok"}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "committed"
    assert isinstance(data["id"], int)

    list_resp = client.get("/api/complaints")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == data["id"]
    assert items[0]["product_name"] == "Amoxicillin Capsules"
    assert items[0]["batch_number"] == "AMX240602"
    assert items[0]["severity"] == "Major"


@pytest.mark.parametrize(
    ("exc_class_name", "expected_status"),
    [
        ("RateLimitError", 429),
        ("AuthenticationError", 502),
        ("PermissionDeniedError", 502),
        ("NotFoundError", 502),
        ("APIConnectionError", 503),
        ("APITimeoutError", 503),
    ],
)
def test_process_maps_ai_service_errors(monkeypatch, exc_class_name, expected_status):
    exc_type = type(exc_class_name, (Exception,), {})
    fake = FakeLLM([exc_type("boom")])
    monkeypatch.setattr(agent, "llm", fake)

    resp = client.post("/api/process", json={"text": "Complaint text"})
    assert resp.status_code == expected_status
