"""Automated tests - run in the GitHub Actions pipeline with `pytest`."""
import pytest

from app.main import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert "20222022686" in body["student"]


def test_create_and_list_todos(client):
    created = client.post("/todos", json={"title": "Finish ESOF401 report"})
    assert created.status_code == 201
    todo = created.get_json()
    assert todo["title"] == "Finish ESOF401 report"
    assert todo["done"] is False

    listed = client.get("/todos").get_json()
    assert len(listed) == 1


def test_update_and_delete_todo(client):
    todo_id = client.post("/todos", json={"title": "Write tests"}).get_json()["id"]

    updated = client.put(f"/todos/{todo_id}", json={"done": True})
    assert updated.status_code == 200
    assert updated.get_json()["done"] is True

    assert client.delete(f"/todos/{todo_id}").status_code == 204
    assert client.get(f"/todos/{todo_id}").status_code == 404


def test_create_without_title_is_rejected(client):
    response = client.post("/todos", json={})
    assert response.status_code == 400


def test_unknown_todo_returns_404(client):
    assert client.get("/todos/9999").status_code == 404


def test_simulated_error_returns_500(client):
    assert client.get("/simulate-error").status_code == 500


def test_metrics_endpoint_exposes_request_counter(client):
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"http_requests_total" in response.data


def test_health_shows_both_students(client):
    student = client.get("/health").get_json()["student"]
    assert "20222022686" in student and "20232022002" in student
