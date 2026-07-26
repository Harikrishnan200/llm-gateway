# LLM Gateway

An enterprise-grade AI Gateway that intelligently routes requests across multiple
LLM providers (Google Gemini, Anthropic Claude, Groq, OpenRouter, Ollama) based on
latency, cost, capability, health, and admin-defined policy.

Built incrementally, milestone by milestone — see `docs/architecture.md` for the
full design (added as the project progresses).

## Status

Early scaffold. Currently implemented:

- Project skeleton (Clean Architecture layout under `app/`)
- FastAPI app factory with a `/api/v1/health` endpoint
- Config loading via Pydantic Settings
- Docker Compose skeleton (app + Postgres + Redis)

Not yet implemented: routing engine, provider adapters, auth, caching, retries,
circuit breaker, observability stack. These land in upcoming milestones.

## Local development

```bash
uv sync
cp .env.example .env
uv run uvicorn app.main:app --reload
```

Then check `http://localhost:8000/api/v1/health`.

## Running with Docker Compose

```bash
docker compose up --build
```
