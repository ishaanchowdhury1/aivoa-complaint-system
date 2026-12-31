from pathlib import Path

from fastapi.testclient import TestClient

import agent
import main

SAMPLE_EMAIL = (
    Path(__file__).resolve().parent.parent / "sample_complaints" / "complaint_email.txt"
).read_text()

README_CORRECTION = (
    "Sorry, the batch number is BMX240602 and the affected quantity is 48 capsules."
)

client = TestClient(main.app)


def test_demo_mode_when_api_key_empty(monkeypatch):
    monkeypatch.setattr(agent, "llm", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert agent.is_demo_mode() is True
    assert agent.get_mode() == "demo"
    assert client.get("/").json() == {"status": "ok", "mode": "demo"}


def test_demo_mode_when_flag_is_one_even_with_key(monkeypatch):
    monkeypatch.setattr(agent, "llm", None)
    monkeypatch.setenv("GROQ_API_KEY", "test-placeholder-key")
    monkeypatch.setenv("DEMO_MODE", "1")
    assert agent.is_demo_mode() is True
    assert agent.get_mode() == "demo"


def test_live_mode_when_api_key_set_and_demo_off(monkeypatch):
    monkeypatch.setattr(agent, "llm", None)
    monkeypatch.setenv("GROQ_API_KEY", "test-placeholder-key")
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert agent.is_demo_mode() is False
    assert agent.get_mode() == "live"


def test_demo_sample_complaint_and_correction(monkeypatch):
    monkeypatch.setattr(agent, "llm", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("DEMO_MODE", "1")

    first = client.post("/api/process", json={"text": SAMPLE_EMAIL, "current_form": {}})
    assert first.status_code == 200
    body1 = first.json()
    assert body1["mode"] == "demo"
    assert body1["intent"] == "new"
    assert body1["form_data"]["product_name"] == "Amoxicillin Capsules"
    assert body1["form_data"]["batch_number"] == "AMX240602"
    assert body1["form_data"]["affected_quantity"] == "12 capsules"
    assert body1["risk"]["status"] == "ok"
    assert body1["risk"]["severity"] == "Major"

    second = client.post(
        "/api/process",
        json={"text": README_CORRECTION, "current_form": body1["form_data"]},
    )
    assert second.status_code == 200
    body2 = second.json()
    assert body2["mode"] == "demo"
    assert body2["intent"] == "correction"
    assert body2["form_data"]["batch_number"] == "BMX240602"
    assert body2["form_data"]["affected_quantity"] == "48 capsules"
    assert body2["form_data"]["product_name"] == "Amoxicillin Capsules"
    assert body2["risk"]["status"] == "ok"
    assert "BMX240602" in body2["risk"]["suggested_next_action"]


def test_demo_unrecognized_complaint_returns_empty_and_honest_reply(monkeypatch):
    monkeypatch.setattr(agent, "llm", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("DEMO_MODE", "1")

    resp = client.post("/api/process", json={"text": "Random unrelated complaint about aspirin batch Z999."})
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "demo"
    assert body["form_data"] == agent.EMPTY_FORM
    assert body["risk"] is None
    assert "valid json" in body["reply"].lower()


def test_demo_unrecognized_product_correction_returns_unavailable_risk(monkeypatch):
    monkeypatch.setattr(agent, "llm", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("DEMO_MODE", "1")

    custom_form = {
        **agent.EMPTY_FORM,
        "product_name": "Ibuprofen Tablets",
        "batch_number": "IBU99001",
    }
    resp = client.post(
        "/api/process",
        json={"text": "Sorry, please re-run risk assessment.", "current_form": custom_form},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "demo"
    assert body["intent"] == "correction"
    assert body["form_data"]["product_name"] == "Ibuprofen Tablets"
    assert body["risk"]["status"] == "unavailable"
    assert "severity" not in body["risk"]
    assert "human" in body["reply"].lower()
