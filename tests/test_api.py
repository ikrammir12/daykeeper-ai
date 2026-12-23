"""Small automated tests for the API. The chat test mocks Groq."""

from fastapi.testclient import TestClient

import app.main as main_module

client = TestClient(main_module.app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_chat_endpoint_uses_llm_service(monkeypatch):
    # Replace the real API call so the test does not need an API key or internet.
    monkeypatch.setattr(main_module, "generate_response", lambda text: f"Echo: {text}")

    response = client.post("/api/chat", json={"text": "Hello Daykeeper"})

    assert response.status_code == 200
    assert response.json() == {"response": "Echo: Hello Daykeeper"}


def test_chat_rejects_empty_text():
    response = client.post("/api/chat", json={"text": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
