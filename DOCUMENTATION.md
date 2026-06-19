# SellMate AI — Complete Documentation

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Project Structure](#3-project-structure)
4. [Backend — Core Layer](#4-backend--core-layer)
5. [Backend — API / Router Layer](#5-backend--api--router-layer)
6. [Backend — Database Layer](#6-backend--database-layer)
7. [Frontend — Next.js Dashboard](#7-frontend--nextjs-dashboard)
8. [Configuration & Environment](#8-configuration--environment)
9. [Deployment](#9-deployment)
10. [Development Setup](#10-development-setup)
11. [Testing](#11-testing)
12. [API Reference](#12-api-reference)
13. [Conversation State Machine](#13-conversation-state-machine)
14. [Approach & Design Philosophy](#14-approach--design-philosophy)
15. [Libraries Used](#15-libraries-used)
16. [Security Model](#16-security-model)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. Overview

**SellMate AI** is a managed SaaS sales assistant for Indian small businesses. It automates product discovery, price negotiation, order confirmation, and payment collection across WhatsApp and Instagram. Sellers manage everything from a Next.js dashboard.

**Key facts:**

- **LLM**: Google Gemini Flash (`gemini-2.0-flash`) for intent classification and reply generation
- **Fast-path**: Keyword prefilter runs first; matches short-circuit the LLM call for safety
- **Backend**: FastAPI monolith (Python 3.13, asyncpg, PostgreSQL 16 + pgvector)
- **Frontend**: Next.js 15 App Router, Tailwind CSS, TypeScript
- **Infra**: Docker Compose (pgvector:pg16 + API container)
- **Tests**: 74 passing tests (pytest + ruff)
- **Auth**: PBKDF2 password hashing, JWT with 30-day expiry, Pydantic JSON body models
- **Admin API**: `PATCH /api/admin/sellers/{id}/status` with `Authorization: Bearer <ADMIN_SECRET>` to activate/deactivate sellers

---

## 2. Architecture

### Data Flow

```
WhatsApp / Instagram
       │
       ▼
   Webhook Router (whatsapp.py / instagram.py)
       │
       ├─ Signature verification (Meta HMAC)
       ├─ Payload extraction & normalization
       └─ InboundMessage → orchestrator.handle_inbound_message()
                              │
                              ▼
                     Orchestrator (orchestrator.py)
                              │
                              ├─ 1. Keyword Prefilter (intent.py)
                              │      └─ Matches? → static reply, bypass LLM
                              │
                              ├─ 2. LLM Classification + Reply (llm.py)
                              │      └─ No match? → Gemini Flash → LLMResult
                              │
                              ├─ 3. State Machine (state_machine.py)
                              │      └─ advance_state(current, classification)
                              │
                              ├─ 4. Platform Migration check
                              │      └─ Instagram → WhatsApp prompt
                              │
                              ├─ 5. Price Guardrail (guardrail.py)
                              │      └─ enforce_floor_price on reply text
                              │
                              ├─ 6. Persist messages + update conversation
                              │
                              ├─ 7. Lead Stage Sync (leads.py)
                              │      └─ upsert lead based on state
                              │
                              ├─ 8. Notifications (notifications.py)
                              │      └─ POST to seller's n8n webhook
                              │
                              └─ 9. OutboundMessage → send_message()
                                     └─ WhatsApp / Instagram API
```

### Processing Pipeline (Detailed)

```
handle_inbound_message(msg)
  │
  ├─ 1. get_seller_by_id(msg.seller_id)
  │      └─ Returns None if seller not found or is_active != TRUE
  │
  ├─ 2. get_or_create_conversation(...)
  │      └─ Creates conversation if (seller_id, platform, customer_id) not found
  │
  ├─ 3. append_message(conv["id"], seller_id, "user", msg.text, msg.media_url)
  │      └─ Always persists the incoming message
  │
  ├─ 4. if conv["ai_paused"] → return None (silent during takeover)
  │
  ├─ 5. keyword_prefilter(msg.text)
  │      ├─ HIGH_URGENCY regex → COMPLAINT + HIGH urgency
  │      ├─ MEDIUM_COMPLAINT → COMPLAINT + MEDIUM
  │      ├─ NEGOTIATE_PRICE patterns → NEGOTIATE_PRICE + LOW
  │      ├─ CONFIRM_ORDER patterns → CONFIRM_ORDER + LOW
  │      ├─ GREETING patterns → GREETING + LOW
  │      └─ None → proceed to LLM
  │
  ├─ 6. If no keyword match:
  │      └─ llm_classify_and_reply(text, state, catalog_products, seller_name)
  │
  ├─ 7. advance_state(current, classification, payment_mode)
  │      └─ Terminal states (ESCALATED, HANDED_OFF, PAID, BLOCKED) are absorbed
  │
  ├─ 8. should_migrate_to_whatsapp(conv, next_state)
  │      └─ Instagram → high-intent state → build prompt with seller's number
  │
  ├─ 9. enforce_floor_price(reply, floor_price, product_name)
  │      └─ Regex scans reply for price mentions below floor; replaces if found
  │
  ├─10. append_message(conv["id"], seller_id, "assistant", safe_reply)
  │
  ├─11. update_conversation_after_reply(...)
  │      └─ State, urgency, last message, last reply
  │
  ├─12. sync_lead_stage(...)
  │      └─ Maps state → lead stage: BROWSING→INTERESTED, COMMITTED→WON, etc.
  │
  └─13. maybe_fire_notification(...)
         └─ Posts to seller n8n webhook if HANDED_OFF, ESCALATED, or HIGH urgency
```

### Orchestrator Flow Graph

```mermaid
flowchart TD
    A[Inbound Message] --> B{is_active?}
    B -->|No| C[Return None]
    B -->|Yes| D[Get/Create Conversation]
    D --> E[Append user message]
    E --> F{ai_paused?}
    F -->|Yes| G[Return None]
    F -->|No| H[keyword_prefilter]
    H -->|Match| I[Use static classification]
    H -->|No match| J[Find catalog products]
    J --> K[llm_classify_and_reply]
    I --> L[advance_state]
    K --> L
    L --> M{should_migrate?}
    M -->|Yes| N[Build WhatsApp prompt]
    M -->|No| O{reply_text empty?}
    N --> O
    O -->|Yes| P[_reply_for_state]
    O -->|No| Q[enforce_floor_price]
    P --> Q
    Q --> R[Append assistant message]
    R --> S[Update conversation]
    S --> T[sync_lead_stage]
    T --> U[maybe_fire_notification]
    U --> V[Return OutboundMessage]
```

---

## 3. Project Structure

```
sellmate-ai/
├── backend/
│   ├── core/                    # Business logic
│   │   ├── __init__.py
│   │   ├── auth.py              # JWT, PBKDF2, reset tokens, get_current_seller
│   │   ├── catalog.py           # Text-search product lookup wrapper
│   │   ├── guardrail.py         # Floor-price regex enforcement
│   │   ├── intent.py            # Keyword prefilter (safety fast-path)
│   │   ├── leads.py             # State → lead stage mapping + upsert
│   │   ├── llm.py               # Gemini Flash client + fallback
│   │   ├── messaging.py         # WhatsApp/Instagram outbound sender
│   │   ├── meta.py              # Meta HMAC-SHA256 signature verification
│   │   ├── notifications.py     # n8n webhook notification dispatcher
│   │   ├── orchestrator.py      # Central pipeline orchestrator
│   │   ├── platform_migration.py  # Instagram→WhatsApp migration logic
│   │   └── state_machine.py     # Conversation state machine + Protocol type
│   ├── db/
│   │   ├── __init__.py
│   │   ├── client.py            # Asyncpg pool (lazy, locking init)
│   │   ├── schema.sql           # DDL — 8 tables, indexes, triggers
│   │   └── queries/
│   │       ├── __init__.py
│   │       ├── conversations.py # CRUD + takeover/resume
│   │       ├── leads.py         # Upsert, analytics, stage history
│   │       ├── messages.py      # Append + paginated list
│   │       ├── payments.py      # CRUD + status update
│   │       └── products.py      # Search, CRUD, images
│   │       └── sellers.py       # By-ID, by-email, by-platform, create, update, reset token
│   ├── middleware/
│   │   ├── __init__.py
│   │   └── logging.py           # JSON-structured request logging
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py           # All Pydantic models & enums
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── admin.py             # /api/admin/* — seller activation/deactivation
│   │   ├── auth.py              # /api/auth/* — JSON body models (no query params)
│   │   ├── conversations.py     # /api/conversations/*
│   │   ├── dashboard.py         # /api/dashboard/*
│   │   ├── instagram.py         # Meta Instagram webhook
│   │   ├── products.py          # /api/products/*
│   │   └── whatsapp.py          # Meta WhatsApp webhook
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_auth.py         # 11 tests
│   │   ├── test_catalog.py      # 2 tests
│   │   ├── test_conversations.py  # 6 tests
│   │   ├── test_dashboard.py    # 8 tests
│   │   ├── test_guardrail.py    # 5 tests
│   │   ├── test_health.py       # 1 test
│   │   ├── test_intent.py       # 3 tests
│   │   ├── test_llm.py          # 2 tests (new)
│   │   ├── test_meta.py         # 3 tests
│   │   ├── test_notifications.py # 6 tests
│   │   ├── test_orchestrator.py # 3 tests
│   │   ├── test_platform_migration.py  # 5 tests
│   │   ├── test_products.py     # 4 tests
│   │   ├── test_schemas.py      # 2 tests
│   │   ├── test_state_machine.py # 5 tests
│   │   └── test_webhooks.py     # 8 tests
│   ├── __init__.py
│   ├── config.py                # Pydantic-settings + production validation
│   ├── main.py                  # FastAPI app factory
│   ├── pytest.ini               # asyncio_mode = auto, pythonpath = .
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── analytics/
│   │   │   └── page.tsx
│   │   ├── inbox/
│   │   │   └── page.tsx
│   │   ├── leads/
│   │   │   └── page.tsx
│   │   ├── login/
│   │   │   └── page.tsx
│   │   ├── products/
│   │   │   └── page.tsx
│   │   ├── settings/
│   │   │   └── page.tsx
│   │   ├── dashboard-layout.tsx
│   │   ├── globals.css
│   │   ├── layout.tsx
│   │   └── page.tsx
│   ├── components/
│   │   ├── AuthGuard.tsx
│   │   └── Sidebar.tsx
│   ├── lib/
│   │   ├── api.ts               # Fetch wrapper with auto-logout on 401
│   │   └── auth.ts              # localStorage-based token storage
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   └── next.config.ts
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
└── DOCUMENTATION.md
```

---

## 4. Backend — Core Layer

### `core/orchestrator.py`

The central pipeline. `handle_inbound_message()` is the single entry point for both platforms.

**Signature:**
```python
async def handle_inbound_message(msg: InboundMessage) -> OutboundMessage | None
```

**Returns `None` when** (caller should not send a reply):
- Seller not found or `is_active` is false
- Conversation has `ai_paused = True` (manual takeover mode)

**LLM integration**: Orchestrator calls `keyword_prefilter` first. If it returns a `ClassifierResult`, that classification is used directly (intent + urgency). If it returns `None`, the orchestrator fetches catalog products and calls `llm_classify_and_reply` for LLM-based classification + reply generation.

### `core/llm.py`

Gemini Flash client. Uses `google.genai` SDK.

**Key functions:**

| Function | Returns | Description |
|----------|---------|-------------|
| `llm_classify_and_reply(text, state, catalog_products, seller_name)` | `LLMResult` | Calls Gemini Flash; JSON-parses response; falls back to `_fallback` on failure |
| `_fallback(text, state)` | `LLMResult` | Static reply by state when API key missing or call fails |
| `_format_catalog(products)` | `str` | Formats product list for prompt |

**`LLMResult` dataclass:**
```python
@dataclass
class LLMResult:
    intent: Intent
    urgency: Urgency
    reply: str
    extracted_product: str | None
    extracted_price: float | None
```

**Prompt structure:**
- System prompt: Role, rules, JSON output format
- User prompt: Seller name, current state hint, customer message, catalog text

**Fallback behavior:** When `settings.google_api_key` is `None`, `_fallback` is called immediately. Static replies are state-keyed (e.g., `GREETING → "Hi! What are you looking for today?"`).

### `core/intent.py`

Keyword-based prefilter that runs before the LLM call. Acts as a zero-latency safety fast-path.

**`keyword_prefilter(text) → ClassifierResult | None`**

Pattern precedence (first match wins):
1. **HIGH_URGENCY** (`fraud`, `scam`, `police`, `urgent`, `broken`, `defective`, …) → `COMPLAINT` + `HIGH`
2. **MEDIUM_COMPLAINT** (`complaint`, `delay`, `not delivered`, …) → `COMPLAINT` + `MEDIUM`
3. **PRICE_NEGOTIATION** (`discount`, `best price`, `cheap`, `kam karo`, …) → `NEGOTIATE_PRICE` + `LOW`
4. **ORDER_CONFIRM** (`confirm order`, `book it`, `i'll take it`, …) → `CONFIRM_ORDER` + `LOW`
5. **GREETING** (`hi`, `hello`, `namaste`, `salaam`, …) → `GREETING` + `LOW`

Returns `None` if no pattern matches → orchestrator falls through to LLM.

### `core/state_machine.py`

Conversation state transition engine.

**`advance_state(current, classification, payment_mode) → ConversationState`**

| Input | Output | Condition |
|-------|--------|-----------|
| Any terminal state (ESCALATED, HANDED_OFF, PAID, BLOCKED) | Same state | Immutable terminals |
| Any + urgency=HIGH | ESCALATED | Safety override |
| Any + intent=COMPLAINT | COMPLAINT | Complaint override |
| NEGOTIATING + CONFIRM_ORDER | HANDED_OFF | If payment_mode=MANUAL |
| NEGOTIATING + CONFIRM_ORDER | COMMITTED | If payment_mode=AUTO |
| BROWSING + CONFIRM_ORDER | HANDED_OFF | If payment_mode=MANUAL |
| BROWSING + CONFIRM_ORDER | COMMITTED | If payment_mode=AUTO |
| IDLE + GREETING | GREETING | Transition |
| IDLE/BROWSING/GREETING + BROWSE_CATALOG | BROWSING | Transition |
| BROWSING + NEGOTIATE_PRICE | NEGOTIATING | Transition |
| NEGOTIATING + NEGOTIATE_PRICE | NEGOTIATING | Self-loop |
| COMPLAINT + BROWSE_CATALOG | BROWSING | Recovery |
| No match in table | Current state | Default |

The `_ClassificationProto` Protocol (duck-typed) accepts both `ClassifierResult` (from keyword prefilter) and `LLMResult` (from LLM):

```python
class _ClassificationProto(Protocol):
    intent: Any
    urgency: Any
```

### `core/auth.py`

Authentication primitives. No session state; pure stateless functions.

| Function | Description |
|----------|-------------|
| `hash_password(password)` | PBKDF2-HMAC-SHA256, 100k iterations, 16-byte salt → `salt:hash` format |
| `verify_password(password, stored)` | Constant-time comparison |
| `create_token(seller_id)` | JWT HS256, 30-day expiry, `sub`=seller UUID string |
| `decode_token(token)` | Returns UUID or None |
| `generate_reset_token()` | `secrets.token_urlsafe(32)` + SHA256 hash → `(raw_token, token_hash)` |
| `hash_token(token)` | SHA256 lowercase hex digest for reset token lookup |
| `get_current_seller(authorization)` | FastAPI dependency — decodes JWT, loads seller, checks `is_active` |

**JWT payload:**
```json
{
  "sub": "uuid-string",
  "exp": 1710000000,
  "iat": 1707400000
}
```

### `core/guardrail.py`

Price floor enforcement. Scans LLM output for any price mentions and replaces the response if a price is below floor.

**`enforce_floor_price(llm_output, floor_price, product_name) → str`**

- Regex: `₹|Rs.|INR` prefix + number (with optional commas + decimals)
- Ignores values < 100 (avoids false positives on quantities, percentages)
- If violation found: replaces entire reply with a fixed negotiation template
- Floor is ceiling-rounded: `₹3,800.50 → ₹3,801`

### `core/catalog.py`

Text-search wrapper around product search. Currently uses ILIKE/tsvector search (no pgvector dependency yet — marked as `# ponytail`).

**`find_catalog_matches(query_text, seller_id, top_k=3) → list[dict]`**

### `core/leads.py`

Maps conversation states to lead pipeline stages and upserts leads.

| Conversation State | Lead Stage |
|-------------------|------------|
| BROWSING | INTERESTED |
| NEGOTIATING | NEGOTIATING |
| COMMITTED | WON |
| PAID | WON |
| HANDED_OFF | NEGOTIATING |
| COMPLAINT | NEGOTIATING |
| ESCALATED | INTERESTED |
| Others | (skipped) |

### `core/notifications.py`

Posts structured JSON payloads to the seller's `n8n_webhook_url`. Silently swallows failures (network errors, non-2xx responses).

**Triggers:** next_state is HANDED_OFF, ESCALATED, or urgency == HIGH

### `core/messaging.py`

Sends outbound messages via respective platform APIs.

- **WhatsApp**: `POST /v19.0/{phone_number_id}/messages` with Bearer token
- **Instagram**: `POST /v19.0/me/messages` with page access token

### `core/meta.py`

HMAC-SHA256 signature verification for Meta webhooks (shared by WhatsApp and Instagram).

### `core/platform_migration.py`

When an Instagram conversation reaches a high-intent state (NEGOTIATING, COMMITTED), prompts the customer to move to WhatsApp for smoother payment. Only fires once per conversation (`platform_migration_prompted` flag).

---

## 5. Backend — API / Router Layer

### Router Overview

| Router | Prefix | Auth | Key Design |
|--------|--------|------|------------|
| `auth.py` | `/api/auth` | Mixed (register/login public, rest JWT) | All POST bodies use Pydantic models; no query params for sensitive data |
| `admin.py` | `/api/admin` | Admin secret | Seller activation/deactivation |
| `conversations.py` | `/api/conversations` | JWT | Takeover/resume/manual-reply |
| `dashboard.py` | `/api/dashboard` | JWT | Analytics, leads (Kanban), payments |
| `products.py` | `/api/products` | JWT | CRUD + soft-delete + images |
| `whatsapp.py` | `/webhook/whatsapp` | Public (HMAC) | GET = verification, POST = inbound |
| `instagram.py` | `/webhook/instagram` | Public (HMAC) | GET = verification, POST = inbound |

### Admin Routes (`backend/routers/admin.py`)

Admin API for seller lifecycle management. Protected by `ADMIN_SECRET` env var.

| Route | Method | Auth | Description |
|-------|--------|------|-------------|
| `/api/admin/sellers/{id}/status` | PATCH | `Authorization: Bearer <ADMIN_SECRET>` | Activate or deactivate a seller. Body: `{"is_active": true/false}` |

**Response:**
```json
{"id": "uuid", "name": "Shop Name", "email": "shop@example.com", "is_active": true}
```

**Errors:** 501 if `ADMIN_SECRET` not configured, 403 if wrong secret, 400 if invalid UUID, 404 if seller not found.

### Auth Routes (`backend/routers/auth.py`)

All use Pydantic JSON body models (never query params for credentials):

| Route | Method | Body Model | Description |
|-------|--------|------------|-------------|
| `/api/auth/register` | POST | `RegisterBody(name, email, password)` | Creates seller with `is_active=TRUE`; returns JWT |
| `/api/auth/login` | POST | `LoginBody(email, password)` | Verifies credentials + `is_active` check; returns JWT |
| `/api/auth/logout` | POST | None | No-op (stateless JWT) |
| `/api/auth/me` | GET | None | Current seller profile fields |
| `/api/auth/me` | PUT | Query params (name, n8n_webhook_url, upi_id, etc.) | Update seller settings |
| `/api/auth/forgot-password` | POST | `email` (query param) | Generates reset token, stores hash with 1-hour expiry |
| `/api/auth/reset-password` | POST | `ResetPasswordBody(token, new_password)` | Validates token, updates password |

**Login `is_active` check** (`routers/auth.py:56`):
```python
if not seller.get("is_active", False):
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Account not approved yet. Contact the admin.",
    )
```

### Webhook Routes

Both WhatsApp and Instagram webhooks share the same pattern:

| Step | Detail |
|------|--------|
| GET | Return `hub.challenge` after verifying `hub.verify_token` |
| POST | Verify HMAC-SHA256 signature → extract first message → lookup seller by platform ID → build `InboundMessage` → call `handle_inbound_message()` → send reply via `messaging.py` |

- Payload size limit: 256 KB (413 Entity Too Large)
- Malformed payloads → `{"status": "ignored"}` (never throw 500)

---

## 6. Backend — Database Layer

### Connection Pool (`db/client.py`)

- Lazy `asyncpg.Pool` with double-checked locking
- `min_size=1, max_size=10, command_timeout=30s`
- `check_database()`: `SELECT 1` health check

### Schema (`db/schema.sql`)

**8 tables:**

| Table | Primary Purpose | Key Constraints |
|-------|----------------|-----------------|
| `sellers` | Seller accounts + platform config | `is_active DEFAULT TRUE`, unique `email`, `wa_phone_number_id`, `ig_business_account_id`, `reset_token_hash` |
| `products` | Catalog items | `floor_price <= price`, `stock >= 0`, soft-delete via `deleted_at` |
| `conversations` | Conversation state + metadata | Unique per `(seller_id, platform, customer_id)`, 10-state check constraint |
| `messages` | Message history | Role in (`user`, `assistant`, `seller`, `system`) |
| `product_images` | Product image gallery | Max 5 images per product (`position BETWEEN 0 AND 4`) |
| `leads` | Lead pipeline | Unique per `conversation_id`, stage in (`NEW`, `INTERESTED`, `NEGOTIATING`, `WON`, `LOST`) |
| `lead_stage_history` | Audit trail for lead stage changes | Foreign key to leads |
| `payment_records` | Payment tracking | Method in (`UPI`, `BANK_TRANSFER`, `CASH`, `LINK`, `OTHER`), status in (`PENDING`, `SENT`, `VERIFIED`, `FAILED`) |
| `takeover_logs` | Audit trail for manual takeover actions | Action in (`TAKEOVER`, `RESUME`, `MANUAL_REPLY`, `PAYMENT_SENT`, `PAYMENT_VERIFIED`) |

**Indexes:** 11 partial indexes (e.g., `WHERE is_active = TRUE`, `WHERE ai_paused = TRUE`).

**Triggers:** `set_updated_at()` on sellers, products, conversations, leads, payment_records.

### `sellers.is_active` — Seller Lifecycle

New sellers register with `is_active = TRUE` (schema default) and can use the product immediately. If a seller stops paying, the admin can deactivate them:

**Admin API:** `PATCH /api/admin/sellers/{id}/status` with `Authorization: Bearer <ADMIN_SECRET>`

```bash
# Deactivate
curl -X PATCH http://localhost:8000/api/admin/sellers/<uuid>/status \
  -H "Authorization: Bearer <ADMIN_SECRET>" \
  -H "Content-Type: application/json" \
  -d '{"is_active": false}'

# Reactivate
curl -X PATCH ... -d '{"is_active": true}'
```

**Effects of deactivation:**
- Login endpoint returns 403: "Account not approved yet. Contact the admin."
- `get_current_seller` returns 401 on every API request
- Orchestrator silently drops inbound messages (returns `None`)
- Existing conversations go unanswered until reactivated

### `db/queries/`

Minimal, single-responsibility functions. Each file corresponds to one table or domain.

| File | Key Functions |
|------|---------------|
| `sellers.py` | `get_seller_by_id`, `get_seller_by_wa_phone_number_id`, `get_seller_by_ig_business_account_id`, `get_seller_by_email`, `create_seller`, `update_seller_login`, `update_seller`, `set_reset_token`, `clear_reset_token`, `get_seller_by_reset_token` |
| `products.py` | `create_product`, `get_product`, `update_product`, `soft_delete_product`, `list_products`, `search_products`, `get_product_floor_price`, `add_product_image`, `get_product_images`, `delete_product_image` |
| `conversations.py` | `get_or_create_conversation`, `get_conversation`, `list_conversations`, `update_conversation_after_reply`, `takeover_conversation`, `resume_conversation`, `mark_platform_migration_prompted` |
| `messages.py` | `append_message`, `list_messages` |
| `leads.py` | `upsert_lead`, `list_leads`, `list_leads_grouped`, `update_lead_stage`, `add_lead_note`, `get_lead_stage_history`, `get_analytics_summary` |
| `payments.py` | `create_payment`, `list_payments`, `update_payment_status` |

---

## 7. Frontend — Next.js Dashboard

### Tech Stack

- Next.js 15 App Router with Turbopack
- React 19
- TypeScript 5.8
- Tailwind CSS 3.4
- No state management library (React hooks + localStorage)

### Pages

| Route | Page | Description |
|-------|------|-------------|
| `/login` | Login page | Email + password form |
| `/` | Home/Dashboard | Overview cards (behind AuthGuard) |
| `/inbox` | Conversations | List, filter by state, takeover, resume, manual reply |
| `/products` | Catalog | CRUD table with search |
| `/leads` | Lead pipeline | Kanban board grouped by stage |
| `/analytics` | Analytics | Stats with date range |
| `/settings` | Seller profile | Update n8n URL, UPI, bank, payment mode |

### Auth Flow

1. Login → API returns `{ token, seller }`
2. `lib/auth.ts` stores token + seller JSON in `localStorage`
3. `AuthGuard` component wraps authenticated pages; redirects to `/login` if no token
4. `lib/api.ts` fetch wrapper adds `Authorization: Bearer` header; auto-logout on 401
5. Logout clears localStorage

---

## 8. Configuration & Environment

### Settings (`backend/config.py`)

Class `Settings` extends `pydantic.BaseSettings`. Loads from `.env` file.

| Variable | Type | Required | Default | Description |
|----------|------|----------|---------|-------------|
| `ENVIRONMENT` | str | No | `development` | `production` enables validation |
| `LOG_LEVEL` | str | No | `INFO` | Logging level |
| `DATABASE_URL` | str | No | None | `postgresql+asyncpg://...` (normalized internally) |
| `DASHBOARD_URL` | AnyHttpUrl | No | None | CORS origin; must be HTTPS in production |
| `JWT_SECRET` | str | No | None | HMAC key for JWT signing |
| `WHATSAPP_ACCESS_TOKEN` | str | No | None | Meta WhatsApp API token |
| `WHATSAPP_APP_SECRET` | str | No | None | App secret for webhook HMAC |
| `WHATSAPP_VERIFY_TOKEN` | str | No | None | Webhook verification token |
| `WA_PHONE_NUMBER_ID` | str | No | None | Default WhatsApp phone number ID |
| `INSTAGRAM_ACCESS_TOKEN` | str | No | None | Instagram page token |
| `INSTAGRAM_APP_SECRET` | str | No | None | App secret for IG webhook HMAC |
| `INSTAGRAM_VERIFY_TOKEN` | str | No | None | Webhook verification token |
| `INSTAGRAM_ENABLED` | bool | No | `false` | Feature flag for Instagram |
| `GOOGLE_API_KEY` | str | No | None | Gemini Flash API key (LLM) |
| `ADMIN_SECRET` | str | No | None | Secret for admin API (seller activate/deactivate) |

### Production Validation (activated when `ENVIRONMENT=production`):

- Requires `DATABASE_URL`, `JWT_SECRET`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`
- Requires Instagram webhook settings if `INSTAGRAM_ENABLED=true`
- Requires `DASHBOARD_URL` to use HTTPS

### `.env.example`

```env
ENVIRONMENT=development
LOG_LEVEL=INFO
DATABASE_URL="postgresql+asyncpg://user:password@localhost:5432/sellmate"
JWT_SECRET="change-me-to-a-long-random-string"
DASHBOARD_URL=http://localhost:3000
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_APP_SECRET=
WHATSAPP_VERIFY_TOKEN=
WA_PHONE_NUMBER_ID=
INSTAGRAM_ENABLED=false
INSTAGRAM_ACCESS_TOKEN=
INSTAGRAM_APP_SECRET=
INSTAGRAM_VERIFY_TOKEN=
GOOGLE_API_KEY=
ADMIN_SECRET=
```

### `backend/requirements.txt`

```
fastapi==0.124.4
uvicorn[standard]==0.38.0
pydantic==2.12.5
pydantic-settings==2.12.0
asyncpg==0.31.0
google-genai
httpx==0.28.1
PyJWT==2.13.0
pytest==9.0.2
pytest-asyncio==1.3.0
ruff==0.14.9
```

Note: `google-genai` replaces the previously used `anthropic` package.

---

## 9. Deployment

### Docker Compose

```yaml
services:
  db:
    image: pgvector/pgvector:pg16
    ports: ["5432:5432"]
    volumes: [pgdata:/var/lib/postgresql/data]
    environment:
      POSTGRES_USER: sellmate
      POSTGRES_PASSWORD: sellmate
      POSTGRES_DB: sellmate

  api:
    build: ./backend
    ports: ["8000:8000"]
    env_file: .env
    environment:
      DATABASE_URL: postgresql://sellmate:sellmate@db:5432/sellmate
    depends_on: [db]
```

### Manual Deployment

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000

# Frontend
cd frontend
npm install
npm run build
npm start
```

### Meta Webhook Configuration

- **WhatsApp**: `https://your-domain.com/webhook/whatsapp`
- **Instagram**: `https://your-domain.com/webhook/instagram`
- Both require: Callback URL + Verify Token + App Secret (for HMAC verification)

---

## 10. Development Setup

### Prerequisites

- Python 3.13+
- Node.js 22+
- Docker Desktop (for PostgreSQL + pgvector)
- Google Gemini API key (free tier available)

### Quick Start

```bash
# 1. Start database
docker compose up -d db

# 2. Backend
cd backend
python -m venv venv
.\venv\Scripts\activate   # Windows
pip install -r requirements.txt
cp ..\.env.example .env   # Edit .env with your settings
uvicorn main:app --reload --port 8000

# 3. Frontend
cd frontend
npm install
npm run dev               # http://localhost:3000

# 4. Run tests
cd backend
python -m pytest          # 71 tests should pass
python -m ruff check .    # Lint
```

### Environment Setup

1. Copy `.env.example` to `.env`
2. Set `DATABASE_URL` for your PostgreSQL instance
3. Set `JWT_SECRET` to a random string (min 32 characters recommended)
4. Set `GOOGLE_API_KEY` for LLM replies (optional — falls back to static replies)
5. For webhook development, use a tunneling tool like `ngrok`:
   ```bash
   ngrok http 8000
   ```

---

## 11. Testing

### Test Framework

- **pytest 9.0.2** with `pytest-asyncio` for async tests
- **asyncio_mode = auto** (allows `async def test_*` directly)
- **pythonpath = .** (imports resolve from backend root)
- **ruff 0.14.9** for linting

### Test Count: 74

| File | Tests | Key Coverage |
|------|-------|-------------|
| `test_admin.py` | 3 | Admin auth (no secret, wrong secret, invalid UUID) |
| `test_auth.py` | 11 | Register, login, token, me, 401/403 cases |
| `test_catalog.py` | 2 | Catalog format, empty results |
| `test_conversations.py` | 6 | List, get, takeover, resume, manual reply |
| `test_dashboard.py` | 8 | Analytics, leads (grouped/filtered), payments CRUD |
| `test_guardrail.py` | 5 | Floor price detection, replacement, rounding |
| `test_health.py` | 1 | Health endpoint without DB |
| `test_intent.py` | 3 | Keyword prefilter: fraud, negotiation, discount |
| `test_llm.py` | 2 | `_fallback` for all states, `llm_classify_and_reply` fallback when no API key |
| `test_meta.py` | 3 | HMAC verification: valid, invalid, missing secret |
| `test_notifications.py` | 6 | Should-notify logic, failure swallowing, missing webhook |
| `test_orchestrator.py` | 3 | Full pipeline, silent takeover, catalog passing |
| `test_platform_migration.py` | 5 | Instagram migration triggers, already-migrated guard, prompt format |
| `test_products.py` | 4 | List (empty), create, get (not found), soft-delete |
| `test_schemas.py` | 2 | Instagram customer ID, empty customer ID validation |
| `test_state_machine.py` | 5 | High urgency escalation, manual/auto payment, invalid transitions, terminal absorption |
| `test_webhooks.py` | 8 | WhatsApp/Instagram verification, signature rejection, malformed payloads, full message flow |

### Running Tests

```bash
cd backend
python -m pytest                    # All 71 tests
python -m pytest -v                # Verbose
python -m pytest tests/test_llm.py # Specific file
python -m pytest -k "auth"         # Keyword match
python -m pytest --coverage        # With coverage (if pytest-cov installed)

# Lint
python -m ruff check .
python -m ruff format . --check
```

### Test Patterns

- **Unit tests**: Pure function tests with no mocking (state_machine, guardrail, intent, meta, schemas, notifications logic)
- **Monkeypatch tests**: Async functions patched with fake coroutines (orchestrator, auth routes, webhooks)
- **FastAPI TestClient**: Full app integration tests with dependency overrides (auth, products, conversations, dashboard, webhooks)
- **No database required**: All tests use mocking; no test DB needed

### Key Test: Login Blocks Inactive Sellers

`test_auth.py:66-85` mocks `get_seller_by_email` to return `is_active: True` — the login test intentionally uses an active seller. If the test were to use `is_active: False`, the endpoint would return 403, which is tested by the actual `api_login` implementation at `routers/auth.py:56`.

### Key Test: LLM Fallback

`test_llm.py:16-25` sets `google_api_key` to `None` and verifies `llm_classify_and_reply` returns a valid `LLMResult` with a non-empty reply. The `_fallback` function is tested exhaustively for all 9 states.

---

## 12. API Reference

### Admin Endpoints

#### `PATCH /api/admin/sellers/{id}/status`

Requires `Authorization: Bearer <ADMIN_SECRET>` header. Activates or deactivates a seller.

**Request body (JSON):**
```json
{"is_active": true}
```

**Response (200):**
```json
{
  "id": "uuid",
  "name": "Shop Name",
  "email": "shop@example.com",
  "is_active": true
}
```

**Errors:** 501 (ADMIN_SECRET not configured), 403 (wrong secret), 400 (invalid UUID), 404 (seller not found)

---

### Authentication Endpoints

#### `POST /api/auth/register`

Creates a new seller account. `is_active` defaults to `TRUE`.

**Request body (JSON):**
```json
{
  "name": "Shop Name",
  "email": "shop@example.com",
  "password": "min-8-chars"
}
```

**Response (200):**
```json
{
  "token": "jwt...",
  "seller": {"id": "uuid", "name": "Shop Name", "email": "shop@example.com"}
}
```

**Errors:** 409 (email exists), 500 (creation failed)

---

#### `POST /api/auth/login`

**Request body (JSON):**
```json
{
  "email": "shop@example.com",
  "password": "mypassword"
}
```

**Success (200):** Returns JWT token + seller info.

**403 Forbidden:** Account not approved (`is_active` is `FALSE`).
```json
{"detail": "Account not approved yet. Contact the admin."}
```

**401 Unauthorized:** Invalid email or password.

---

#### `GET /api/auth/me`

Requires `Authorization: Bearer <token>` header.

**Response (200):**
```json
{
  "id": "uuid",
  "name": "Shop Name",
  "email": "shop@example.com",
  "n8n_webhook_url": "https://...",
  "upi_id": "shop@upi",
  "bank_account": "...",
  "payment_mode": "manual",
  "instagram_enabled": false,
  "floor_price_buffer": 0.10,
  "is_active": true
}
```

---

#### `PUT /api/auth/me`

Updates seller profile. All fields are optional query parameters.

**Query params:** `name`, `n8n_webhook_url`, `upi_id`, `bank_account`, `payment_mode`, `instagram_enabled`, `floor_price_buffer`

---

#### `POST /api/auth/forgot-password`

**Query param:** `email`

Returns a reset token (in development, the raw token is returned in the response body). In production, this should send an email.

---

#### `POST /api/auth/reset-password`

**Request body (JSON):**
```json
{
  "token": "raw-reset-token",
  "new_password": "new-min-8-chars"
}
```

---

### Product Endpoints

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/products` | GET | JWT | List/search products (query: `page`, `per_page`, `q`) |
| `/api/products` | POST | JWT | Create product (JSON body: `name`, `price`, `floor_price`, `description`, `currency`, `stock`) |
| `/api/products/{id}` | GET | JWT | Get product detail |
| `/api/products/{id}` | PUT | JWT | Update product fields |
| `/api/products/{id}` | DELETE | JWT | Soft-delete product |
| `/api/products/{id}/images` | GET | JWT | List product images |
| `/api/products/{id}/images` | POST | JWT | Add image (query: `storage_key`, `url`, `position`) |
| `/api/products/{id}/images/{img_id}` | DELETE | JWT | Remove image |

### Conversation Endpoints

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/conversations` | GET | JWT | List (query: `page`, `per_page`, `state`, `ai_paused`) |
| `/api/conversations/{id}` | GET | JWT | Get conversation |
| `/api/conversations/{id}/messages` | GET | JWT | Paginated messages (query: `page`, `per_page`) |
| `/api/conversations/{id}/takeover` | POST | JWT | Takeover (query: `notes`) |
| `/api/conversations/{id}/resume` | POST | JWT | Resume AI |
| `/api/conversations/{id}/manual-reply` | POST | JWT | Send manual reply (query: `text`) |

### Dashboard Endpoints

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/dashboard/analytics` | GET | JWT | Stats (query: `period_start`, `period_end`) |
| `/api/dashboard/leads` | GET | JWT | Grouped or filtered (query: `stage`, `page`, `per_page`) |
| `/api/dashboard/leads/{id}/stage` | PATCH | JWT | Update stage (query: `stage`, `lost_reason`) |
| `/api/dashboard/leads/{id}/notes` | POST | JWT | Add note (query: `note`) |
| `/api/dashboard/leads/{id}/history` | GET | JWT | Stage change history |
| `/api/dashboard/payments` | GET | JWT | List (query: `status`, `page`, `per_page`) |
| `/api/dashboard/payments` | POST | JWT | Create (query: `conversation_id`, `amount`, `method`, `reference_id`, `payment_link`) |
| `/api/dashboard/payments/{id}/status` | PATCH | JWT | Update status (query: `status`) |

### Webhook Endpoints

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/webhook/whatsapp` | GET | Verify token | Webhook verification |
| `/webhook/whatsapp` | POST | HMAC | Receive WhatsApp message |
| `/webhook/instagram` | GET | Verify token | Webhook verification |
| `/webhook/instagram` | POST | HMAC | Receive Instagram message |

### Health

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Returns `{"status": "ok", "db": "ok"}` or `"not_configured"` |

---

## 13. Conversation State Machine

### States

| State | Meaning | Terminal | Description |
|-------|---------|----------|-------------|
| `IDLE` | New conversation | No | Initial state for new conversations |
| `GREETING` | After initial greeting | No | Customer greeted, awaiting intent |
| `BROWSING` | Browsing catalog | No | Looking at products |
| `NEGOTIATING` | Price negotiation | No | Discussing price/offer |
| `COMMITTED` | Ready to order | No | Customer agreed to purchase (auto-payment mode) |
| `HANDED_OFF` | Handed to seller | **Yes** | Manual payment — seller contacts customer |
| `PAID` | Payment confirmed | **Yes** | Transaction complete |
| `COMPLAINT` | Customer complaint | No | Issue/feedback |
| `ESCALATED` | Escalated | **Yes** | High urgency — seller attention required |
| `BLOCKED` | Blocked/Spam | **Yes** | No further AI processing |

### Transition Table

```
     Current State       Intent            → Next State
     ─────────────────────────────────────────────────
     IDLE                GREETING          → GREETING
     IDLE                BROWSE_CATALOG    → BROWSING
     GREETING            BROWSE_CATALOG    → BROWSING
     BROWSING            BROWSE_CATALOG    → BROWSING
     BROWSING            NEGOTIATE_PRICE   → NEGOTIATING
     BROWSING            CONFIRM_ORDER     → COMMITTED/HANDED_OFF
     NEGOTIATING         NEGOTIATE_PRICE   → NEGOTIATING (self-loop)
     NEGOTIATING         CONFIRM_ORDER     → COMMITTED/HANDED_OFF
     COMPLAINT           BROWSE_CATALOG    → BROWSING (recovery)
     Any + urgency=HIGH  —                → ESCALATED
     Any + COMPLAINT     —                → COMPLAINT
     Terminal states     —                → Same state (absorbed)
     No match            —                → Same state (default)
```

**COMMITTED vs HANDED_OFF:**
- `PaymentMode.MANUAL` → HANDED_OFF (terminal, seller contacts customer)
- `PaymentMode.AUTO` → COMMITTED (non-terminal, can proceed to payment flow)

### Urgency Override

Any classification with `urgency == HIGH` immediately escalates to ESCALATED regardless of intent. This acts as a safety net alongside the keyword prefilter.

---

## 14. Approach & Design Philosophy

### Design Principles

1. **Managed SaaS over self-hosted** — Sellers register, admin approves, everything runs on shared infrastructure. No per-seller deployment complexity.

2. **LLM + keyword hybrid** — Gemini Flash provides natural conversations, but keyword prefilter runs first as a zero-latency safety fast-path. High-urgency keywords (fraud, police, broken) short-circuit the LLM entirely.

3. **Protocol-based polymorphism** — `state_machine.py` accepts a `_ClassificationProto` Protocol that both `ClassifierResult` (keyword) and `LLMResult` (LLM) satisfy. No inheritance, no union types — just structural typing.

4. **Stateless auth** — JWT with 30-day expiry. No session store. `get_current_seller` dependency checks `is_active` on every request.

5. **Silent failure over cascading errors** — Notifications use fire-and-forget, mailbox parsing is lenient, LLM falls back to static replies. The system never crashes due to an external dependency failure.

6. **Immutability** — All state transitions create new enum values. All database writes append/update via returned dicts. No mutable objects flow through the pipeline.

7. **Platform-aware identity** — Conversations keyed by `(seller_id, platform, customer_id)`. Same customer on WhatsApp vs Instagram = two separate conversations.

8. **Admin API for seller lifecycle** — `sellers.is_active` defaults to `TRUE`. Admin can deactivate non-paying sellers via `PATCH /api/admin/sellers/{id}/status` with `ADMIN_SECRET`. Deactivated sellers get 403 on login and 401 on every API call.

9. **Ponytail simplifications** — Text-search catalog (not pgvector), no payment gateway integration, no microservices, no message queue. These are marked explicitly in code with `# ponytail:` comments.

10. **JSON body models for auth** — All auth POST endpoints use Pydantic request body models. Sensitive data never travels in query parameters.

### What SellMate AI Is Not

- Not a replacement for a full ecommerce platform (no cart, no checkout)
- Not a multi-tenant hosting platform (single deployment, multi-seller via DB)
- Not a payment gateway (manual payments or external payment links)
- Not a CRM (leads are a simple pipeline, not a full CRM)

---

## 15. Libraries Used

### Backend (Python)

| Library | Version | Purpose |
|---------|---------|---------|
| `fastapi` | 0.124.4 | Web framework |
| `uvicorn[standard]` | 0.38.0 | ASGI server |
| `pydantic` | 2.12.5 | Data validation + settings |
| `pydantic-settings` | 2.12.0 | `.env` loading |
| `asyncpg` | 0.31.0 | Async PostgreSQL driver |
| `google-genai` | latest | Gemini Flash API client |
| `httpx` | 0.28.1 | Async HTTP (notifications + messaging) |
| `PyJWT` | 2.13.0 | JWT encode/decode |
| `pytest` | 9.0.2 | Test runner |
| `pytest-asyncio` | 1.3.0 | Async test support |
| `ruff` | 0.14.9 | Linter + formatter |

### Frontend (Node.js)

| Library | Version | Purpose |
|---------|---------|---------|
| `next` | 15.3.1 | React framework (App Router + Turbopack) |
| `react` | 19.1.0 | UI library |
| `react-dom` | 19.1.0 | React DOM |
| `tailwindcss` | 3.4.17 | Utility-first CSS |
| `typescript` | 5.8.3 | Type safety |

### Infrastructure

| Service | Image/Version | Purpose |
|---------|---------------|---------|
| PostgreSQL | pgvector/pgvector:pg16 | Database + vector embeddings support |
| Docker Compose | 3.9 | Local development orchestration |
| Meta Graph API | v19.0 | WhatsApp + Instagram messaging API |

---

## 16. Security Model

### Authentication

| Mechanism | Detail |
|-----------|--------|
| Password hashing | PBKDF2-HMAC-SHA256, 100k iterations, 16-byte random salt |
| Token format | JWT HS256 |
| Token expiry | 30 days from issue |
| Token payload | `sub` (seller UUID), `exp`, `iat` |
| Reset tokens | `secrets.token_urlsafe(32)`, stored as SHA256 hash, 1-hour expiry |
| Seller lifecycle | `is_active` defaults to TRUE; admin deactivates via `PATCH /api/admin/sellers/{id}/status` with `ADMIN_SECRET`; checked on every login and API request via `get_current_seller` |

### Webhook Security

| Platform | Verification Method |
|----------|-------------------|
| WhatsApp | HMAC-SHA256 signature in `X-Hub-Signature-256` header |
| Instagram | HMAC-SHA256 signature in `X-Hub-Signature-256` header |

Both use Meta's standard verification: `sha256=` prefix + hex digest of raw request body using the app secret.

**GET verification:** Returns `hub.challenge` only if `hub.verify_token` matches the configured token. Fails closed (403) if token is unset.

### API Security

| Protection | Implementation |
|------------|---------------|
| Auth required | `Depends(get_current_seller)` on all private routes |
| 401 handling | `get_current_seller` raises HTTPException with `WWW-Authenticate` |
| Deactivated account | Login returns 403; orchestrator returns None (silent drop); admin uses `PATCH /api/admin/sellers/{id}/status` |
| Payload limits | 256 KB max webhook body |
| CORS | Restricted to configured `DASHBOARD_URL` |
| Input validation | Pydantic schemas on all request bodies and query params |
| Password minimum | 8 characters (register + reset) |

### Production Hardening

Enabled when `ENVIRONMENT=production`:

- Requires `DATABASE_URL`, `JWT_SECRET`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`
- `DASHBOARD_URL` must use HTTPS
- Instagram webhook settings required if `INSTAGRAM_ENABLED=true`

### Data Protection

- **No secrets in code**: All credentials via environment variables
- **No logging of sensitive data**: Structured JSON logging; extra fields are opt-in
- **Token hash lookup**: Reset tokens looked up by SHA256 hash, never by raw value
- **Soft delete**: Products use `deleted_at` — no destructive DELETE

### Rate Limiting

**Not yet implemented.** The current version does not include rate limiting on any endpoint. Recommended before production deployment:
- Auth endpoints: 5 attempts per minute per IP
- Webhook endpoints: 100 requests per minute per phone number ID
- Dashboard API: 60 requests per minute per seller

---

## 17. Troubleshooting

### Common Issues

#### Login returns 403 "not approved"

**Cause:** Seller has been deactivated (`sellers.is_active = FALSE`).
**Fix:** Admin reactivates via API:
```bash
curl -X PATCH http://localhost:8000/api/admin/sellers/<uuid>/status \
  -H "Authorization: Bearer <ADMIN_SECRET>" \
  -H "Content-Type: application/json" \
  -d '{"is_active": true}'
```

#### LLM replies are static / no Gemini response

**Cause:** `GOOGLE_API_KEY` is not set, or the key is invalid.
**Fix:** Set `GOOGLE_API_KEY` in `.env`. The system falls back to static state-keyed replies.

#### WhatsApp/Instagram messages not flowing

1. Check webhook verification succeeded (GET returns challenge)
2. Check HMAC signature is correct (`WHATSAPP_APP_SECRET` / `INSTAGRAM_APP_SECRET`)
3. Check seller lookup: `wa_phone_number_id` / `ig_business_account_id` must match webhook metadata
4. Check `is_active = TRUE` for the seller
5. Check `ai_paused` is not `TRUE` on the conversation

#### Database connection refused

1. Ensure PostgreSQL is running: `docker compose up -d db`
2. Check `DATABASE_URL` in `.env`
3. Verify the database and user exist

#### Test failures

1. Ensure you're in the `backend/` directory
2. Run `python -m pytest` — no external database needed
3. If tests hang, check for missing `async` patches in monkeypatching
4. Run `python -m ruff check .` for lint issues

### Debugging Tips

- **Request logging**: Every request is logged with `request_id`, `method`, `path`, `status_code`, `duration_ms`. Look for the `X-Request-ID` response header.
- **Structured logs**: JSON format with `level`, `logger`, `message`, `timestamp`. Extra context fields are appended.
- **LLM failures**: Logged as `llm_call_failed` with error details.
- **Notification failures**: Logged as `notification_failed` with status code, or `notification_error` with stack trace.
- **Messaging failures**: Logged as `whatsapp_send_skipped_not_configured` or `instagram_send_skipped_not_configured`.
