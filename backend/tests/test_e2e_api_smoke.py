from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health() -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_chat_and_audit_roundtrip() -> None:
    body = {"conversation_id": "conv-e2e", "customer_id": "C001", "message": "show me my balance"}
    r = client.post("/chat", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["conversation_id"] == "conv-e2e"
    assert data.get("audit_id")

    a = client.get(f"/audit/{data['audit_id']}")
    assert a.status_code == 200
    audit = a.json()
    assert audit["conversation_id"] == "conv-e2e"
    assert audit["message"] == body["message"]
    assert "events" in audit


def test_streaming_sse_contains_final() -> None:
    body = {
        "conversation_id": "conv-e2e-stream",
        "customer_id": "C001",
        "message": "do i qualify for a loan",
        "stream": True,
    }
    r = client.post("/chat/stream", json=body)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")

    text = r.text
    assert "event: final" in text
