# SupportMind — AI Customer Support Agent Platform

> Upload your docs. Deploy an intelligent support chatbot in minutes.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          Client / Browser                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│              FastAPI Application  (port 8000)                    │
│                                                                  │
│  POST /documents/upload ──► Celery Task Queue ──► Worker         │
│  POST /chat             ──► RAG Pipeline                         │
│  GET  /analytics/summary ──► PostgreSQL Aggregations             │
│  GET  /health           ──► DB + Redis + ChromaDB ping           │
│  POST /webhooks/trigger ──► HTTP POST with HMAC sig              │
└──────┬───────────────────────────────────┬───────────────────────┘
       │                                   │
       ▼                                   ▼
┌─────────────┐   ┌──────────────┐   ┌────────────────────────────┐
│  PostgreSQL  │   │    Redis     │   │         ChromaDB            │
│              │   │              │   │                             │
│ orgs         │   │ Task broker  │   │ Vector embeddings           │
│ documents    │   │ Query cache  │   │ (text-embedding-3-small)    │
│ conversations│   │ (1hr TTL)    │   │ Cosine similarity search    │
│ messages     │   │ Conv cache   │   │ Per-org collections         │
│ query_logs   │   │ (30min TTL)  │   │                             │
│ webhooks     │   │              │   │                             │
└─────────────┘   └──────────────┘   └────────────────────────────┘
                             │
                             ▼
                   ┌──────────────────┐
                   │  Celery Worker   │
                   │                  │
                   │ ingestion_task   │──► OpenAI Embeddings API
                   │ webhook_task     │──► External webhook URLs
                   └──────────────────┘
```

---

## Features

- **Multi-format ingestion** — PDF, DOCX, plain text, and web URLs
- **RAG pipeline** — OpenAI `text-embedding-3-small` + ChromaDB + `gpt-4o-mini`
- **Conversation memory** — PostgreSQL-persisted, Redis-cached (last 10 messages)
- **Redis caching** — SHA256-keyed query cache with 1-hour TTL
- **Async Celery workers** — background ingestion + webhook delivery with retries
- **Webhook system** — HMAC-signed HTTP POST notifications with exponential backoff
- **Analytics API** — query logging, top questions, avg response time, cache hit rate
- **Health endpoint** — live DB / Redis / ChromaDB status checks
- **Multi-tenant ready** — per-org ChromaDB collections and data isolation

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11 + FastAPI (async) |
| Task Queue | Celery + Redis broker |
| Vector DB | ChromaDB |
| LLM | OpenAI gpt-4o-mini |
| Embeddings | OpenAI text-embedding-3-small |
| Database | PostgreSQL 15 + SQLAlchemy async |
| Cache | Redis 7 |
| Document Loaders | LangChain (PDF, DOCX, Web) |
| Text Splitting | RecursiveCharacterTextSplitter |
| Validation | Pydantic v2 |
| Migrations | Alembic (async) |
| Containerization | Docker + docker-compose |
| CI/CD | GitHub Actions |

---

## Quick Start

```bash
# 1. Clone and configure
git clone <repo-url>
cd supportmind
cp .env.example .env
# Edit .env — set OPENAI_API_KEY, WEBHOOK_SECRET

# 2. Start all services
docker-compose up --build

# 3. API is live at:
#    http://localhost:8000/docs  (Swagger UI)
#    http://localhost:8000/redoc (ReDoc)
```

---

## API Endpoints

### Documents

```bash
# Upload a PDF
curl -X POST http://localhost:8000/api/v1/documents \
  -F "file=@manual.pdf"

# Upload a web URL
curl -X POST http://localhost:8000/api/v1/documents \
  -F "url=https://example.com/faq"

# List all documents
curl http://localhost:8000/api/v1/documents

# Get document details
curl http://localhost:8000/api/v1/documents/{doc_id}

# Delete a document (removes vectors too)
curl -X DELETE http://localhost:8000/api/v1/documents/{doc_id}
```

### Chat

```bash
# Send a message
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is your refund policy?", "session_id": "user-abc"}'

# List conversations
curl http://localhost:8000/api/v1/chat/conversations

# Get conversation history
curl http://localhost:8000/api/v1/chat/conversations/{conv_id}/history

# Delete conversation
curl -X DELETE http://localhost:8000/api/v1/chat/conversations/{conv_id}
```

### Analytics

```bash
# Summary (last 7 days)
curl http://localhost:8000/api/v1/analytics/summary

# Summary for 30 days
curl "http://localhost:8000/api/v1/analytics/summary?period_days=30"

# Top 10 questions
curl http://localhost:8000/api/v1/analytics/top-questions
```

### Webhooks

```bash
# Register a webhook
curl -X POST http://localhost:8000/api/v1/webhooks/register \
  -H "Content-Type: application/json" \
  -d '{"url": "https://your-app.com/hook", "events": ["document.processed", "chat.answered"]}'

# Manually trigger a webhook
curl -X POST http://localhost:8000/api/v1/webhooks/trigger \
  -H "Content-Type: application/json" \
  -d '{"event_type": "document.processed", "payload": {"document_id": "abc"}}'

# List registered webhooks
curl http://localhost:8000/api/v1/webhooks
```

### Health

```bash
curl http://localhost:8000/health
# {"status":"healthy","services":{"database":"up","redis":"up","chromadb":"up"}}
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL async URL | required |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `CHROMADB_HOST` | ChromaDB host | `localhost` |
| `CHROMADB_PORT` | ChromaDB port | `8001` |
| `OPENAI_API_KEY` | OpenAI API key | required |
| `WEBHOOK_SECRET` | HMAC signing secret | required |
| `CELERY_BROKER_URL` | Celery broker (Redis) | `redis://localhost:6379/1` |
| `CELERY_RESULT_BACKEND` | Celery result backend | `redis://localhost:6379/2` |

---

## How the RAG Pipeline Works

1. **Ingest** — User uploads PDF/DOCX/URL → Celery queues `process_document` task
2. **Chunk** — LangChain `RecursiveCharacterTextSplitter` splits into 1000-token chunks (200 overlap)
3. **Embed** — OpenAI `text-embedding-3-small` generates vectors for each chunk
4. **Store** — Chunk vectors stored in ChromaDB (per-org collection); metadata in PostgreSQL
5. **Query** — User sends question → SHA256 hash checked against Redis cache
6. **Retrieve** — Cache miss: embed question → ChromaDB cosine similarity → top 5 chunks
7. **Generate** — Chunks injected into prompt → `gpt-4o-mini` generates grounded answer
8. **Cache** — Answer + sources cached in Redis for 1 hour
9. **Log** — Query logged to PostgreSQL for analytics
10. **Notify** — Webhook fired asynchronously via Celery

---

## Running Tests

```bash
pip install -r requirements.txt aiosqlite
pytest tests/ -v --asyncio-mode=auto
```

---

## Database Migrations

```bash
# Generate a new migration
alembic revision --autogenerate -m "describe change"

# Apply migrations
alembic upgrade head

# Roll back one step
alembic downgrade -1
```

---

## Webhook Events

| Event | Trigger |
|---|---|
| `document.processed` | Ingestion completed successfully |
| `document.failed` | Ingestion failed |
| `chat.answered` | Chat query answered |

All webhook requests include an `X-SupportMind-Signature: sha256=<hmac>` header for verification.


## OUTPUT
![alt text](<Screenshot 2026-05-16 211654.png>) 
![alt text](<Screenshot 2026-05-16 211702.png>)