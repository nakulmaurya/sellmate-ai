# SellMate AI

WhatsApp + Instagram AI sales assistant for small businesses. Automates product discovery, negotiation, order confirmation, and payment collection across messaging platforms. Uses **Google Gemini Flash** for intelligent replies.

## Architecture

```
WhatsApp/Instagram → Webhook → Router → Orchestrator → Reply
                    ↓                          ↓
               Keyword Prefilter           State Machine
               Gemini Flash LLM            Lead Sync
               Catalog Search              Notifications
               Price Guardrail
```

**Backend:** FastAPI monolith, Python 3.13, asyncpg, PostgreSQL + pgvector  
**Frontend:** Next.js 15 App Router, Tailwind CSS  
**Infra:** Docker Compose (pgvector:pg16 + API)

## Project Structure

```
backend/
├── core/                  # Business logic
│   ├── auth.py            # JWT, password hashing, reset tokens
│   ├── catalog.py         # Text-search product lookup
│   ├── guardrail.py       # Price floor enforcement
│   ├── intent.py          # Keyword prefilter (safety fast-path)
│   ├── leads.py           # Lead stage sync from conversation state
│   ├── llm.py             # Google Gemini Flash classification + reply
│   ├── messaging.py       # WhatsApp/Instagram outbound sender
│   ├── meta.py            # Meta webhook signature verification
│   ├── notifications.py   # n8n webhook notifications
│   ├── orchestrator.py    # Central inbound → prefilter → LLM → state → reply → sync → notify
│   ├── platform_migration.py  # Instagram → WhatsApp migration helper
│   └── state_machine.py   # Conversation state machine
├── db/
│   ├── client.py          # Asyncpg pool
│   ├── schema.sql         # Phase 1 DDL (8 tables)
│   └── queries/           # Data access layer
├── routers/               # API routes
│   ├── admin.py            # /api/admin/* — seller activation/deactivation
│   ├── auth.py            # /api/auth/* — JSON body models (no query params)
│   ├── conversations.py   # /api/conversations/*
│   ├── dashboard.py       # /api/dashboard/*
│   ├── products.py        # /api/products/*
│   ├── whatsapp.py        # Meta WhatsApp webhook
│   └── instagram.py       # Meta Instagram webhook
├── models/
│   └── schemas.py         # Pydantic models
├── tests/                 # 74 tests, pytest + ruff
├── config.py              # Settings + production validation
└── main.py                # App factory
```

## Setup

```bash
# Backend
cd backend
python -m venv venv
venv\Scripts\activate   # Windows
pip install -r requirements.txt
python -m pytest        # 74 tests should pass

# Database
docker compose up -d    # pgvector + API

# Frontend
cd frontend
npm install
npm run dev
```

## Environment

Copy `.env.example` to `.env` and configure:

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `JWT_SECRET` | Yes | HMAC key for JWT (min 32 chars recommended) |
| `GOOGLE_API_KEY` | No | Gemini Flash key (fallback to static replies if unset) |
| `ADMIN_SECRET` | No | Secret for admin API (seller activate/deactivate) |
| `WHATSAPP_APP_SECRET` | Yes | Meta app secret for webhook signatures |
| `WHATSAPP_VERIFY_TOKEN` | Yes | Webhook verification token |

## API Overview

| Route | Auth | Description |
|-------|------|-------------|
| `POST /api/auth/register` | No | Create seller account (is_active=TRUE immediately) |
| `POST /api/auth/login` | No | Login, returns JWT |
| `PATCH /api/admin/sellers/{id}/status` | Admin secret | Activate/deactivate seller |
| `GET /api/auth/me` | JWT | Current seller profile |
| `PUT /api/auth/me` | JWT | Update profile/settings |
| `GET /api/products` | JWT | List/search products |
| `POST /api/products` | JWT | Create product |
| `GET /api/conversations` | JWT | Inbox (filter by state, ai_paused) |
| `POST /api/conversations/{id}/takeover` | JWT | Manual takeover |
| `GET /api/dashboard/analytics` | JWT | Stats (with date range) |
| `GET /api/dashboard/leads`| JWT | Kanban grouped or filtered |
| `GET/POST /api/webhooks/whatsapp` | No | Meta WhatsApp webhook |
| `GET/POST /api/webhooks/instagram` | No | Meta Instagram webhook |

## Key Design Decisions

- **LLM-powered replies**: Gemini Flash generates intent classification + natural reply. Keyword prefilter runs first as safety fast-path for high urgency
- **Admin API**: `PATCH /api/admin/sellers/{id}/status` with `Authorization: Bearer <ADMIN_SECRET>` to activate/deactivate sellers
- **Platform-aware identity**: conversations keyed by `(platform, customer_id)` — WhatsApp + Instagram share one orchestrator
- **State machine**: 10 conversation states with terminal state absorption
- **Lead sync**: auto-triggered from orchestrator after every state transition
- **Notifications**: direct POST to seller n8n webhook URL; failures silently swallowed
- **Auth**: PBKDF2 password hashing, JWT with 30-day expiry, JSON body models (no query params)
- **Ponytail simplifications**: text-search catalog (not pgvector), no payment gateway integration, no microservices

## Testing

```bash
cd backend
python -m pytest              # 74 tests
python -m ruff check .        # lint
```
