import json, logging, os, socket, sys, time
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from opentelemetry import trace
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

DB = os.getenv("DATABASE_URL")
memory: list[dict] = []  # used only when there is no database

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["path"])
TODOS = Counter("todos_created_total", "Todos created")

log = logging.getLogger("todo")
log.setLevel(logging.INFO)
log.addHandler(logging.StreamHandler(sys.stdout))


def connect():
    return psycopg.connect(DB, connect_timeout=3)


@asynccontextmanager
async def lifespan(_):
    if DB:
        for attempt in range(30):
            try:
                with connect() as c:
                    # lock so that several replicas don't create the table at once
                    c.execute("SELECT pg_advisory_xact_lock(1)")
                    c.execute("CREATE TABLE IF NOT EXISTS todos (id serial PRIMARY KEY, title text NOT NULL)")
                break
            except psycopg.OperationalError:
                if attempt == 29:
                    raise
                time.sleep(2)
    yield


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def observe(request: Request, call_next):
    start, status = time.perf_counter(), 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        took = time.perf_counter() - start
        REQUESTS.labels(request.method, path, status).inc()
        LATENCY.labels(path).observe(took)
        if path not in ("/metrics", "/health"):
            ctx = trace.get_current_span().get_span_context()
            log.info(json.dumps({
                "method": request.method, "path": path, "status": status,
                "duration_ms": round(took * 1000, 2),
                "trace_id": format(ctx.trace_id, "032x") if ctx.is_valid else None,
            }))


class Todo(BaseModel):
    title: str = Field(min_length=1, max_length=200)


@app.get("/")
def index():
    return {"app": "todo", "instance": socket.gethostname()}


@app.get("/health")
def health():
    if DB:
        try:
            with connect() as c:
                c.execute("SELECT 1")
        except psycopg.Error:
            raise HTTPException(503, "database unavailable")
    return {"status": "ok"}


@app.get("/todos")
def list_todos():
    if not DB:
        return memory
    with connect() as c:
        rows = c.execute("SELECT id, title FROM todos ORDER BY id").fetchall()
    return [{"id": i, "title": t} for i, t in rows]


@app.post("/todos", status_code=201)
def add_todo(todo: Todo):
    if DB:
        with connect() as c:
            new_id = c.execute("INSERT INTO todos (title) VALUES (%s) RETURNING id", (todo.title,)).fetchone()[0]
    else:
        new_id = len(memory) + 1
        memory.append({"id": new_id, "title": todo.title})
    TODOS.inc()
    return {"id": new_id, "title": todo.title}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
