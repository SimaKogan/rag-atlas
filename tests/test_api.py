from fastapi.testclient import TestClient

from app.main import app
from app.rag import get_rag


def test_ingest_then_ask_roundtrip(rag):
    app.dependency_overrides[get_rag] = lambda: rag
    c = TestClient(app)
    assert c.post("/documents", json={"doc_id": "faq", "text": "Refunds are issued within 14 days."}).status_code == 201
    body = c.post("/ask", json={"question": "Within how many days are refunds issued?"}).json()
    assert body["grounded"] and "14 days" in body["answer"]
    app.dependency_overrides.clear()


def test_validation_rejects_bad_input(rag):
    app.dependency_overrides[get_rag] = lambda: rag
    c = TestClient(app)
    assert c.post("/ask", json={"question": "?"}).status_code == 422
    assert c.post("/documents", json={"doc_id": "", "text": "x"}).status_code == 422
    assert c.post("/documents/async", json={"doc_id": "a", "text": "b"}).status_code == 503
    app.dependency_overrides.clear()
