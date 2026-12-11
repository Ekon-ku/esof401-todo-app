"""To-Do API - ESOF401 Final Assignment.

Endpoints
---------
GET    /health            application status
GET    /metrics           Prometheus metrics
GET    /todos             list all to-dos
POST   /todos             create a to-do   {"title": "..."}
GET    /todos/<id>        get one to-do
PUT    /todos/<id>        update a to-do   {"title": "...", "done": true}
DELETE /todos/<id>        delete a to-do
GET    /simulate-error    always fails with 500 (used to demo error logs/alerts)
"""
import os
import threading
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.logging_config import STUDENT, setup_logging

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

# ---------------------------------------------------------------- metrics ---
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5),
)
TODOS_CREATED = Counter("todos_created_total", "Number of to-dos created")


class TodoStore:
    """Very small in-memory store, safe for multiple threads."""

    def __init__(self):
        self._items = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def list(self):
        with self._lock:
            return list(self._items.values())

    def get(self, todo_id):
        with self._lock:
            return self._items.get(todo_id)

    def add(self, title):
        with self._lock:
            item = {"id": self._next_id, "title": title, "done": False}
            self._items[self._next_id] = item
            self._next_id += 1
            return item

    def update(self, todo_id, title=None, done=None):
        with self._lock:
            item = self._items.get(todo_id)
            if item is None:
                return None
            if title is not None:
                item["title"] = title
            if done is not None:
                item["done"] = bool(done)
            return item

    def delete(self, todo_id):
        with self._lock:
            return self._items.pop(todo_id, None)


def create_app():
    app = Flask(__name__)
    logger = setup_logging()
    store = TodoStore()
    started_at = time.time()

    # ------------------------------------------------- request hooks ---
    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record_request(response):
        if request.path == "/metrics":  # don't measure the scraper itself
            return response
        duration = time.perf_counter() - g.get("start", time.perf_counter())
        # url_rule gives "/todos/<int:todo_id>" instead of "/todos/7",
        # which keeps the number of Prometheus label values small.
        endpoint = request.url_rule.rule if request.url_rule else "unknown"
        REQUEST_COUNT.labels(request.method, endpoint, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, endpoint).observe(duration)

        extra = {
            "method": request.method,
            "path": request.path,
            "status": response.status_code,
            "duration_ms": round(duration * 1000, 2),
            "client_ip": request.remote_addr,
        }
        if response.status_code >= 500:
            logger.error("request failed", extra=extra)
        elif response.status_code >= 400:
            logger.warning("client error", extra=extra)
        else:
            logger.info("request completed", extra=extra)
        return response

    # ---------------------------------------------------- endpoints ---
    @app.get("/health")
    def health():
        return jsonify(
            status="ok",
            service="todo-api",
            version=APP_VERSION,
            student=STUDENT,
            uptime_seconds=round(time.time() - started_at, 1),
            todos=len(store.list()),
        )

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    @app.get("/todos")
    def list_todos():
        return jsonify(store.list())

    @app.post("/todos")
    def create_todo():
        data = request.get_json(silent=True) or {}
        title = str(data.get("title", "")).strip()
        if not title:
            return jsonify(error="'title' is required"), 400
        if len(title) > 200:
            return jsonify(error="'title' must be at most 200 characters"), 400
        item = store.add(title)
        TODOS_CREATED.inc()
        logger.info("todo created", extra={"todo_id": item["id"]})
        return jsonify(item), 201

    @app.get("/todos/<int:todo_id>")
    def get_todo(todo_id):
        item = store.get(todo_id)
        if item is None:
            return jsonify(error=f"todo {todo_id} not found"), 404
        return jsonify(item)

    @app.put("/todos/<int:todo_id>")
    def update_todo(todo_id):
        data = request.get_json(silent=True) or {}
        title = data.get("title")
        if title is not None and not str(title).strip():
            return jsonify(error="'title' cannot be empty"), 400
        item = store.update(todo_id, title=title, done=data.get("done"))
        if item is None:
            return jsonify(error=f"todo {todo_id} not found"), 404
        logger.info("todo updated", extra={"todo_id": todo_id})
        return jsonify(item)

    @app.delete("/todos/<int:todo_id>")
    def delete_todo(todo_id):
        if store.delete(todo_id) is None:
            return jsonify(error=f"todo {todo_id} not found"), 404
        logger.info("todo deleted", extra={"todo_id": todo_id})
        return "", 204

    @app.get("/simulate-error")
    def simulate_error():
        # Deliberately raise so we can see error logs, the error-rate panel
        # and the Prometheus alert during the demo.
        raise RuntimeError("simulated failure for observability demo")

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        if hasattr(exc, "code") and isinstance(exc.code, int):  # Flask HTTP errors (404, 405...)
            return jsonify(error=exc.description), exc.code
        logger.exception("unhandled exception", extra={"error": str(exc)})
        return jsonify(error="internal server error"), 500

    logger.info("todo-api started", extra={})
    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
