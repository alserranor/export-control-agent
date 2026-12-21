"""Web app smoke test with the agent stubbed out (no API calls)."""
from fastapi.testclient import TestClient

import app.main as main
from agent.loop import AgentResult


def test_ask_endpoint(monkeypatch):
    monkeypatch.setattr(main, "run_agent", lambda q: AgentResult(answer="ok [EU 2B001, 2026-09-21]",
                                                               tool_calls=[{"name": "get_entry"}]))
    client = TestClient(main.app)
    assert client.get("/healthz").json() == {"ok": True}
    assert "Export Control Agent" in client.get("/").text
    data = client.post("/ask", json={"question": "What is 2B001?"}).json()
    assert data["answer"].startswith("ok") and data["tool_calls"] == ["get_entry"]
    assert client.post("/ask", json={"question": ""}).status_code == 422
