from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").status_code == 200


def test_create_and_list():
    assert client.post("/todos", json={"title": "devops"}).status_code == 201
    assert any(t["title"] == "devops" for t in client.get("/todos").json())


def test_empty_title_rejected():
    assert client.post("/todos", json={"title": ""}).status_code == 422


def test_metrics():
    assert "http_requests_total" in client.get("/metrics").text
