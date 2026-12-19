"""
ESOF401 Software Deployment - Final Project
Task API: a very small REST service used to demonstrate deployment tooling
(Docker, GitHub Actions, Prometheus + Grafana, Loki).

Author : Shahd Moftah
Course : ESOF401 Software Deployment (final project)
"""

import json
import logging
import os
import sys
import time
import uuid

from flask import Flask, Response, jsonify, request
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Histogram,
                               generate_latest)
from werkzeug.exceptions import HTTPException

# ---------------------------------------------------------------------------
# 1. Project identity (also visible in /health, in the logs, and on screenshots)
# ---------------------------------------------------------------------------
APP_NAME = "esof401-task-api"
AUTHOR = "Shahd Moftah"
STUDENT_ID = "YOUR_STUDENT_ID"   # <-- change this to your real student number


# ---------------------------------------------------------------------------
# 2. Logging: one JSON object per line, written to standard output.
#    Docker collects stdout, and Promtail reads Docker's log files, so the same
#    line appears in the terminal, in `docker logs` and in Grafana (Loki),
#    where it can be filtered by level.
# ---------------------------------------------------------------------------
class JsonFormatter(logging.Formatter):
    """Turns a log record into one line of structured JSON."""

    def format(self, record):
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logging.basicConfig(level=logging.INFO, handlers=[handler])

log = logging.getLogger(APP_NAME)
# Flask's own request logger would print every request a second time.
# We log requests ourselves in the middleware below, so keep Flask quiet.
logging.getLogger("werkzeug").setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# 3. Prometheus metrics.
#    These are simple counters/histograms that Prometheus reads from /metrics.
# ---------------------------------------------------------------------------
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
)
TASKS_CREATED = Counter(
    "tasks_created_total",
    "Total number of tasks created",
)

app = Flask(__name__)

# In-memory "database". It is simple on purpose: this project is about
# deployment and observability, not about databases.
TASKS = {}


# ---------------------------------------------------------------------------
# 4. Middleware: time every request, log it, and count it for Prometheus.
# ---------------------------------------------------------------------------
@app.before_request
def start_timer():
    request._start_time = time.time()


@app.after_request
def log_and_count(response):
    duration = time.time() - getattr(request, "_start_time", time.time())
    endpoint = request.url_rule.rule if request.url_rule else request.path
    REQUEST_COUNT.labels(request.method, endpoint, response.status_code).inc()
    REQUEST_LATENCY.labels(endpoint).observe(duration)
    log.info(
        "%s %s -> %s (%.1f ms)",
        request.method,
        request.path,
        response.status_code,
        duration * 1000,
    )
    return response


# ---------------------------------------------------------------------------
# 5. Endpoints
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    """Liveness/readiness check used by Docker, CI and monitoring."""
    return jsonify(
        {
            "status": "ok",
            "service": APP_NAME,
            "author": AUTHOR,
            "student_id": STUDENT_ID,
        }
    )


@app.get("/tasks")
def list_tasks():
    """Return every task."""
    return jsonify({"count": len(TASKS), "tasks": list(TASKS.values())})


@app.post("/tasks")
def create_task():
    """Create a task. Body: {"title": "some text"}"""
    data = request.get_json(silent=True)

    # A body that is not a JSON object (a list, a number, broken JSON) is a
    # client error, and it is logged at ERROR level because it means the
    # caller is sending something the API cannot work with.
    if not isinstance(data, dict):
        log.error("Invalid request body: expected a JSON object")
        return jsonify({"error": "body must be a JSON object"}), 400

    if not isinstance(data.get("title"), str) or not data["title"].strip():
        log.warning("Rejected task creation: missing or empty 'title'")
        return jsonify({"error": "field 'title' is required"}), 400

    task = {
        "id": uuid.uuid4().hex[:8],
        "title": data["title"].strip(),
        "done": bool(data.get("done", False)),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    TASKS[task["id"]] = task
    TASKS_CREATED.inc()
    log.info("Task created id=%s title=%s", task["id"], task["title"])
    return jsonify(task), 201


@app.get("/tasks/<task_id>")
def get_task(task_id):
    """Return one task by id."""
    task = TASKS.get(task_id)
    if task is None:
        log.warning("Task not found id=%s", task_id)
        return jsonify({"error": "task not found"}), 404
    return jsonify(task)


@app.delete("/tasks/<task_id>")
def delete_task(task_id):
    """Delete one task by id."""
    if TASKS.pop(task_id, None) is None:
        log.warning("Task not found (delete) id=%s", task_id)
        return jsonify({"error": "task not found"}), 404
    log.info("Task deleted id=%s", task_id)
    return jsonify({"deleted": task_id})


# ---------------------------------------------------------------------------
# 6. Safety net: an unexpected exception is logged at ERROR level with its
#    traceback and answered with a 500, instead of crashing the request.
# ---------------------------------------------------------------------------
@app.errorhandler(Exception)
def handle_unexpected_error(error):
    if isinstance(error, HTTPException):
        return error
    log.exception("Unhandled error while handling %s %s", request.method, request.path)
    return jsonify({"error": "internal server error"}), 500


# ---------------------------------------------------------------------------
# 7. Metrics endpoint. Prometheus scrapes this path every 5 seconds.
#    This is an infrastructure endpoint, not one of the four API endpoints.
# ---------------------------------------------------------------------------
@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    log.info(
        "Starting %s | author=%s | student_id=%s | port=%s",
        APP_NAME,
        AUTHOR,
        STUDENT_ID,
        port,
    )
    # Local development server. Inside Docker the app is started with gunicorn
    # (see the Dockerfile), which is a production-grade WSGI server.
    app.run(host="0.0.0.0", port=port)
