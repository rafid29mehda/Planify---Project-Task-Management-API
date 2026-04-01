from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1.router import api_router
from app.api.v1.endpoints.websocket import router as ws_router, ConnectionManager
from app.cache.client import get_redis_pool, close_redis_pool
from app.config import settings
from app.core.exceptions import (
    TaskFlowException,
    taskflow_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
)
from app.core.logging import setup_logging
from app.core.middleware import RequestLoggingMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    setup_logging(level="DEBUG" if settings.is_development else "INFO")

    # Initialize Redis pool
    get_redis_pool()

    # Initialize WebSocket connection manager
    app.state.connection_manager = ConnectionManager()

    yield

    # Shutdown
    await close_redis_pool()


limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])

app = FastAPI(
    title="TaskFlow API",
    description=(
        "A production-grade project & task management API demonstrating FastAPI, "
        "PostgreSQL, Redis caching, Celery background tasks, WebSockets, and more."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── Middleware ──────────────────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)

# ── Exception Handlers ──────────────────────────────────────────────────────
app.add_exception_handler(TaskFlowException, taskflow_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# ── Routes ──────────────────────────────────────────────────────────────────
app.include_router(api_router)
app.include_router(ws_router)


@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint for load balancers and monitoring."""
    return {"status": "healthy", "version": "1.0.0"}
