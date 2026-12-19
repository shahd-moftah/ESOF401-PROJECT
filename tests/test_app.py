"""
Automated tests for the Task API.

Run them from the project root with:
    python -m pytest -q
(or inside Docker: docker compose exec app python -m pytest -q)
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import TASKS, app  # noqa: E402


@pytest.fixture
def client():
    """A fresh test client with an empty task store for every test."""
    app.config.update(TESTING=True)
    TASKS.clear()
    with app.test_client() as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["service"] == "esof401-task-api"


def test_create_task(client):
    response = client.post("/tasks", json={"title": "write the report"})
    assert response.status_code == 201
    body = response.get_json()
    assert body["title"] == "write the report"
    assert body["done"] is False
    assert len(body["id"]) == 8


def test_create_task_requires_title(client):
    response = client.post("/tasks", json={})
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_create_task_rejects_non_object_body(client):
    response = client.post("/tasks", json=[1, 2, 3])
    assert response.status_code == 400
    assert response.get_json()["error"] == "body must be a JSON object"


def test_list_tasks(client):
    client.post("/tasks", json={"title": "one"})
    client.post("/tasks", json={"title": "two"})
    response = client.get("/tasks")
    assert response.status_code == 200
    assert response.get_json()["count"] == 2


def test_get_task(client):
    created = client.post("/tasks", json={"title": "find me"}).get_json()
    response = client.get("/tasks/" + created["id"])
    assert response.status_code == 200
    assert response.get_json()["title"] == "find me"


def test_get_unknown_task_returns_404(client):
    assert client.get("/tasks/doesnotexist").status_code == 404


def test_delete_task(client):
    created = client.post("/tasks", json={"title": "delete me"}).get_json()
    assert client.delete("/tasks/" + created["id"]).status_code == 200
    assert client.get("/tasks/" + created["id"]).status_code == 404


def test_delete_unknown_task_returns_404(client):
    assert client.delete("/tasks/doesnotexist").status_code == 404


def test_metrics_exposes_prometheus_format(client):
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"http_requests_total" in response.data
