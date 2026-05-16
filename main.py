import uuid
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import structlog

from app.database import init_db
from app.routes import documents, chat, analytics, webhooks, health

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    log.info("app_started", version="1.0.0")
    yield
    log.info("app_shutdown")


app = FastAPI(
    title="SupportMind API",
    description="AI-powered customer support platform with RAG pipeline",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    rid = str(uuid.uuid4())[:8]
    request.state.request_id = rid
    t0 = time.monotonic()
    response = await call_next(request)
    ms = int((time.monotonic() - t0) * 1000)
    response.headers["X-Request-ID"] = rid
    log.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        ms=ms,
        rid=rid,
    )
    return response


app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(analytics.router)
app.include_router(webhooks.router)
app.include_router(health.router)
