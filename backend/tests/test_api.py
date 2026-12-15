"""HTTP-level tests for the FastAPI app."""
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_root_lists_endpoints():
    assert "/api/predict" in client.get("/").json()["endpoints"]


def test_predict_returns_score():
    res = client.post("/api/predict", json={"text": "I am certain this works."})
    assert res.status_code == 200
    assert "score_percent" in res.json()


def test_predict_rejects_whitespace_only_text():
    assert client.post("/api/predict", json={"text": "   "}).status_code == 422


def test_predict_rejects_oversized_text():
    assert client.post("/api/predict", json={"text": "a" * 10001}).status_code == 422


def test_info_reports_model_and_metrics():
    body = client.get("/api/info").json()
    assert body["ml_ready"] is True
    assert body["metrics"]["best_model"] == body["best_model"]
