# Planify — Project & Task Management API

A backend API for managing projects, tasks, and teams — built with FastAPI, PostgreSQL, Redis, Celery, and WebSockets. I built this to get comfortable with a production-style async Python stack, covering the parts that most tutorials skip over: proper auth flows, caching, background jobs, real-time updates, and clean architecture.

The frontend is a minimal kanban board (React + Tailwind) that's enough to actually demo the API working end-to-end.

---

## Stack

**Backend:** FastAPI · PostgreSQL (Supabase) · SQLAlchemy 2.0 async · Alembic · Redis · Celery · WebSockets

**Frontend:** React 18 · Vite · Tailwind CSS

**Infra:** Docker Compose · GitHub Actions

---

## Why I built it this way

A few things I specifically wanted to practice:

- **Repository + service pattern** — keeping route handlers thin and business logic in a proper service layer. Makes testing much easier and keeps concerns separated.
- **Async everywhere** — SQLAlchemy 2.0 async engine, aioredis, non-blocking throughout.
- **Redis beyond caching** — project lists are cached with TTL-based invalidation, but also using Redis for refresh token blacklisting on logout.
- **Celery for real background work** — assignment notifications, a daily digest job scheduled via Celery Beat.
- **WebSockets for live updates** — the kanban board reflects task moves in real time across tabs without polling.

---

## Getting started

**Prerequisites:** Python 3.12, Redis, PostgreSQL (or a free Supabase project)

```bash
git clone https://github.com/yourusername/planify
cd planify/backend

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# set DATABASE_URL, SECRET_KEY, REDIS_URL

alembic upgrade head
uvicorn app.main:app --reload
```

Frontend:
```bash
cd frontend
npm install && npm run dev
```

Or spin everything up with Docker:
```bash
cp .env.example .env
docker-compose up --build
# API: http://localhost:8000/docs
# App: http://localhost:3000
```

---

## Tests

No external services needed — tests run against SQLite:

```bash
cd backend
pytest tests/ -v --cov=app
```

Mix of unit tests (JWT logic, slug generation, role checks) and integration tests (full endpoint flows via httpx).

---

## Project layout

```
backend/
  app/
    api/v1/endpoints/   # route handlers — thin, just validation + delegation
    services/           # business logic
    repositories/       # DB access, BaseRepository[T]
    models/             # SQLAlchemy ORM models
    schemas/            # Pydantic schemas
    cache/              # Redis client, cache keys
    workers/            # Celery tasks
    core/               # security, exceptions, logging, middleware
  tests/
    unit/
    integration/
  alembic/versions/

frontend/
  src/
    pages/              # Login, Register, Projects, Board (kanban)
    hooks/              # useProjectWebSocket with reconnect backoff
    api/                # axios client with JWT interceptor
```

---

## API

Auth: `POST /api/v1/auth/register` · `POST /api/v1/auth/login` · `POST /api/v1/auth/refresh` · `POST /api/v1/auth/logout` · `GET /api/v1/auth/me`

Projects: full CRUD, member invites, activity log

Tasks: CRUD with status/priority/assignee filtering, full-text title search, reordering, status changes that broadcast via WebSocket

Comments: nested under tasks

WebSocket: `ws://host/ws/projects/{id}?token={jwt}` — live board updates

Rate limiting: 5 req/min on login, 100 req/min globally

---

## Environment variables

See `.env.example` for the full list. The required ones:

```
SECRET_KEY=          # any long random string
DATABASE_URL=        # postgresql+asyncpg://...
REDIS_URL=           # redis://localhost:6379/0
ALLOWED_ORIGINS=     # http://localhost:3000
```

Email (Celery tasks) is opt-in — set `EMAILS_ENABLED=true` and fill in SMTP config.

---

## Known limitations / TODO

- WebSocket connections are tracked in-memory, so live updates won't work across multiple backend replicas. Redis Pub/Sub would fix that.
- Celery tasks and WebSocket paths have lower test coverage — those need proper integration tests with mocked services.
- Drag-and-drop reorder is implemented in the API (`PATCH /tasks/reorder`) but not yet wired into the board UI.
