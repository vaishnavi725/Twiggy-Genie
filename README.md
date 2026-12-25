# Twiggy Genie

Production-style AI food-ordering platform with hard backend safety guardrails, a **hybrid semantic menu RAG retriever**, a **multi-agent LangGraph pipeline** (`Planner` → `Search Agent` → `CartSafetyGate` → `Order Agent`), a remote **Streamable HTTP MCP server** at `/mcp`, and a responsive React web app supporting 6 languages, voice ordering, shared-link group orders, live order SSE tracking, and IST/weather suggestions.

## Live Deployment URLs
- **Frontend (Vercel):** https://twiggy-genie-w6zy.vercel.app/ *(proxies `/api/*`, `/mcp/*`, and `/health` to Fly.io via `frontend/vercel.json`)*
- **Backend API (Fly.io `fra`):** https://twiggy-genie-api-vk.fly.dev
- **Health Check:** https://twiggy-genie-api-vk.fly.dev/health
- **Remote MCP Server (Streamable HTTP, Bearer JWT):** https://twiggy-genie-api-vk.fly.dev/mcp/
- **Database:** Supabase PostgreSQL (`eu-west-1`, default-deny RLS enabled on all **19** app tables + `alembic_version` = **20** total; **0** public policies)
- **Repository:** https://github.com/vaishnavi725/Twiggy-Genie

---

## Architecture Overview
```mermaid
flowchart LR
    UI["Genie Web App (React + Vite + TS)"] -->|REST + SSE + JWT| API["FastAPI Commerce API (/api/*)"]
    INSP["MCP Client / Inspector"] -->|Bearer JWT + JSON-RPC| MCP["Remote MCP Server (/mcp/)"]
    API --> PLAN["LangGraph Planner"]
    PLAN --> SA["Search Agent + HybridMenuRAG"]
    PLAN --> OA["Order Agent + CartSafetyGate"]
    SA --> MCP
    OA --> MCP
    MCP --> SVC["Shared Domain Services + Hard Guardrails"]
    API --> SVC
    SVC --> DB[("Supabase PostgreSQL 16 / SQLite dev")]
    SIM["Order Simulator Worker"] --> DB
```

- **Single source of truth for safety:** REST endpoints, all 8 MCP tools, and the LangGraph agent share the exact same domain services and deterministic guardrails (`backend/app/guardrails/*`). Prompts never replace backend enforcement.
- **Database & RLS:** Backend connects strictly via `DATABASE_URL` (no anon/service-role keys required in app code). Migrations live in `backend/alembic/versions/`:
  1. `0001_initial_schema.py` — core users, profiles, addresses, preferences, restaurants, dishes, allergens, dietary tags, carts, orders, confirmations, status history, conversations, messages, audit logs.
  2. `0002_enable_rls_all_tables.py` — enables default-deny Row Level Security on all 17 initial tables with zero public policies.
  3. `0003_perf_indexes.py` — query-performance indexes.
  4. `0004_group_orders.py` — `group_orders` and `group_order_items` tables with default-deny RLS enabled (zero public policies).

---

## Complete Requirements & Feature Status
| Area | Requirement | Status | Implementation / Notes |
|---|---|---|---|
| **M1** | Auth, Sign-up & Profile | Ready | `POST /api/auth/register` & `/login`, Profile (`diet`, `allergens`, `default_budget`, `city`, saved addresses). Every cart & order belongs to one user. Verified live on Vercel + Supabase. |
| **M2** | Commerce API & Lifecycle | Ready | Search/filter (`city`, `cuisine`, `diet`, `allergens`, `price_band`, `rating`, `ETA`, `open_only`), menus, single-restaurant cart, Haversine ETA, `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` / `CANCELLED` simulator. Blocks closed & permanently closed restaurants. |
| **M3** | Remote MCP Server (`/mcp/`) | Ready | Streamable HTTP, Bearer JWT auth (`401` + `WWW-Authenticate: Bearer` when missing/invalid), 8 tools with typed Pydantic input & output schemas, verified with MCP Inspector CLI. `place_order` requires valid, unexpired, single-use `confirmation_id` from `preview_order`. |
| **M4** | Genie Multi-Turn Agent | Ready | LangGraph 4-node router (`planner` → `search_agent` → `order_agent`), multi-turn (`"add the first one"`, `"make it two"`, `"swap the paneer for something less spicy"`, `"checkout"` → `"yes"`), duplicate-add guard, one clarifying question when ambiguous. |
| **M5** | Code-Based Guardrails | Ready | Enforced in Python: diet (`veg`/`jain`/`eggetarian`/`nonveg`), allergens (`blank = UNKNOWN` blocked for allergic users), budget, cross-city delivery block, closed-restaurant block, high-value extra confirmation (`> ₹2,000`), prompt-injection sanitization & `<untrusted_data>` framing. |
| **M6** | Automated Evals | Ready | `40/40` dataset suite, `25/25` curated suite, `11/11` multi-turn suite (`use_llm_polish=False` deterministic path; details below). |
| **G1** | Streaming Replies & Tool Trace | Ready | `POST /api/chat/stream` SSE emits live agent steps and MCP tool calls inline in chat. |
| **G2** | Preference Memory (`"your usual"`) | Ready | Re-validates past order items against current diet, allergens, budget, and IST hours; previews without auto-placing. |
| **G3** | Live Order Tracking via SSE | Ready | `GET /api/orders/stream` authenticated per-user SSE (`order_snapshot` + `order_update`), auto-reconnect backoff (`1s → 15s`), `10s` polling fallback only when disconnected. |
| **Bonus** | Voice Ordering (STT + TTS) | Ready *(manual audio pending)* | Client-side Web Speech API for all 6 locales (`en-IN`, `hi-IN`, `kn-IN`, `ta-IN`, `te-IN`, `mr-IN`). Editable transcript (no auto-send), `speechSynthesis` TTS muted ON by default, hidden when unsupported. Verified in Vitest & Chromium UI/permission-denied/Android emulation; physical mic audio capture not yet manually recorded. |
| **Bonus** | 6 Languages + Hinglish | Ready | UI translation files + chat parsing/replies in **English, Hindi, Kannada, Tamil, Telugu, Marathi** (including mixed Romanized Hinglish/regional text). |
| **Bonus** | Group Orders (Shared Link) | Ready *(live open-hours add/import pending)* | `/group/<share_code>` & `/api/group-orders`: per-participant safety checks, opaque `participant_key` isolation, host-only lock/import (checks host safety, combined qty ≤ `50`, expiry; never auto-places) & cancel (`OPEN`-only). Unauth `401`, non-host `403`, closed `422`, and cancel `409` verified live; live item-add happy path awaits `10:00 IST` opening (covered by pytest). |
| **Bonus** | Time-of-Day (IST) & Weather Suggestions | Ready | `GET /api/suggestions` + Home `"Picked for Right Now"` strip: 5 IST meal slots (`breakfast`/`lunch`/`snacks`/`dinner`/`late_night`), live Open-Meteo weather (`15m` cache, `60s` failure negative-cache, `2.5s` timeout, honest fallback), manual pills (`Auto/Rainy/Hot/Cool/Clear`), `422` on invalid weather, cross-city address guard. Hard safety filters always run first. |

---

## Features Deep Dive

### 1. Frontend Pages & UX (`frontend/src/components/`)
- **`AuthPage.tsx` (Sign in / Create account):** Two-column warm food-app login card with **Sign in / Create account** toggle (full name, email, password, confirm password, 6 cities, 4 diets, 7 allergens + `None`, default budget) plus 3 one-click demo cards using the real login endpoint.
- **`GenieIntro.tsx` (Post-login canvas intro):** Word-reveal `<canvas>` animation (`genie-words`) using local food images from `frontend/public/images/`. Plays after every fresh login (not on refresh or deep links), with immediate **Order Now →**, **Skip**, and `prefers-reduced-motion` still mode.
- **`MarketplaceHome.tsx` (`/`):** City selector, search bar, cuisine chips, real API filters (veg, open now, rating, price band, ETA, sort), `"Picked for Right Now"` IST/weather suggestions strip, and distinct illustrative cuisine photography.
- **`GenieChatPage.tsx` (`/chat`):** Streaming SSE chat, expandable multi-agent + MCP tool-call trace, left-aligned example prompts, hidden internal IDs (`D0001`/`R001`), live cart & `SafeBasketProof` panel, two-phase preview/confirm gate (`> ₹2,000` hold check), mic STT/TTS voice ordering, and inline live `CookingTracker`.
- **`DiscoverPage.tsx` (`/discover`):** Sticky category tabs (`Biryani & Rice`, `Mains`, `South Indian`, `Chinese`, `Street Food`, `Healthy`, `Desserts`), grouped base-dish variant selector (preserving per-option `dish_id`, price, diet, allergens, blocked state), menu search/sort/veg filter, and replace-cart confirmation dialog on restaurant mismatch (`409`).
- **`GroupOrderPage.tsx` (`/group` & `/group/<share_code>`):** Create shared links, paste a code or full `/group/<code>` URL, live loading skeleton for menu, per-participant basket grouped by `participant_key`, explicit `"Closed now"` / `"Blocked"` / `"Expired"` button states, remove own/host items, host `"Move to My Cart & Preview"`, and `"Cancel Group Order"`.
- **`OrdersPage.tsx` (`/orders`) & `CookingTracker.tsx`:** Real-time animated SVG cooking tracker for all 6 order statuses (`PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`, `CANCELLED`), progress bar, real ETA, and cancel action. Respects `prefers-reduced-motion`.
- **`ProfilePage.tsx` (`/profile`):** Update diet, allergens, default budget, city, and delivery addresses.
- **Languages (`frontend/src/i18n/`):** Persistent language switcher on login and header for English (`en`), Hindi (`hi`), Kannada (`kn`), Tamil (`ta`), Telugu (`te`), and Marathi (`mr`).
- **Illustrative Licensed Food Photos:** 24 distinct freely licensed Wikimedia Commons cuisine photos (`3` per cuisine across 8 cuisines) plus `hero-pizza.jpg` stored in `frontend/public/images/` and attributed in [ATTRIBUTION.md](frontend/public/images/ATTRIBUTION.md). Marked as **illustrative** because the supplied dataset contains no images.

### 2. Hybrid Semantic Menu RAG & Multi-Agent Pipeline
- **`backend/app/agents/menu_rag.py`:** Offline pure-Python BM25 + character 3-gram cosine + culinary concept expansion over dish names, cuisines, sanitized descriptions, and dietary/spice facets. **Hard backend filters always run after retrieval — RAG can never override diet, allergens, budget, ETA, or open hours.**
- **`backend/app/agents/genie_agent.py` & `backend/app/mcp/executor.py`:** Minimal 4-node **LangGraph** router (`planner` → `search_agent` / `order_agent`). Both agents call the exact 8 registered MCP tool functions in-process with `ContextVar`-scoped `user_id` and a non-closing DB session proxy.
- **`backend/app/guardrails/cart_gate.py`:** Deterministic `CartSafetyGate` runs before every cart mutation (quantity bounds, IST open hours, diet, allergens incl. blank=`UNKNOWN`, prompt-injection hygiene).

### 3. Group Orders Hardening (`backend/app/services/group_order_service.py`)
- All `/api/group-orders` routes require Bearer JWT auth (no anonymous writes).
- Each friend's addition is validated against **that friend's own** diet, allergens (`blank = UNKNOWN`), and IST open hours.
- Participants are grouped by `participant_user_id` internally and serialized with an opaque SHA-256 `participant_key` (never raw `user_id`), preventing same-name collisions.
- `import_to_host_cart` is host-only (`403` otherwise), checks expiry (`GROUP_EXPIRED`), checks open hours and cross-city delivery feasibility, rejects combined dish quantity `> 50` (`INVALID_QUANTITY`, never silently clamps), and validates **every item against the host's own diet/allergens** (`HOST_SAFETY_CONFLICT`) *before* modifying the host's cart or setting `status = "LOCKED"`. Never auto-places an order.
- `cancel_group` is host-only and allowed only while `status == "OPEN"` (`409 GROUP_NOT_OPEN` for already `LOCKED`/`CANCELLED` groups).

### 4. Time-of-Day (IST) & Weather Suggestions (`backend/app/services/suggestions_service.py`)
- 5 IST meal slots: `breakfast` (`05:00–10:59`), `lunch` (`11:00–15:59`), `snacks` (`16:00–18:59`), `dinner` (`19:00–22:59`), `late_night` (`23:00–04:59`).
- Optional live weather via free keyless Open-Meteo (`2.5s` timeout, `15 min` success cache, `60s` failure negative-cache, honest `"unavailable"` fallback).
- `?weather=` strictly validated via `Literal["auto", "rainy", "hot", "cold", "clear"]` (`422` otherwise).
- Saved address coordinates are used **only** when `normalize_city(addr.city) == requested_city`; otherwise the requested city's centroid is used to prevent bogus cross-city ETAs.
- Permanently closed restaurants are never suggested; diet, allergen (`blank = UNKNOWN`), and budget filters always execute first.

---

## REST API Reference
| Group | Method & Path | Auth | Purpose |
|---|---|---|---|
| Health | `GET /health` | Public | Service status, env, dataset counts (`120` restaurants, `3000` dishes), config defaults |
| Auth | `POST /api/auth/register` | Public | Sign up new user + profile (`201`, duplicate email `409`) |
| Auth | `POST /api/auth/login` | Public | Log in and issue Bearer JWT |
| Eval Contract | `POST /api/eval/token` | Public | Create fresh eval user from `{diet, allergens, city, budget}` → `{"token": "..."}` |
| Users | `GET /api/users/me`, `PATCH /api/users/me` | JWT | Read/update profile (`diet`, `allergens`, `default_budget`, `city`) |
| Addresses | `GET /api/users/me/addresses`, `POST /api/users/me/addresses`, `DELETE /api/users/me/addresses/{address_id}` | JWT | Manage saved delivery addresses |
| Preferences | `GET /api/users/me/preferences`, `PUT /api/users/me/preferences` | JWT | Read/upsert user preferences |
| Restaurants | `GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}` | Optional JWT | Search/filter restaurants with ETA, open status & safe dish counts |
| Menus | `GET /api/restaurants/{restaurant_id}/menu`, `GET /api/dishes/{dish_id}` | Optional JWT | Menu with per-user safety annotations (`include_excluded`) & dish details |
| Cart | `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` | JWT | Strictly user-isolated, single-restaurant cart with safety checks |
| Orders | `POST /api/orders/preview` | JWT | Compute exact total, ETA & single-use `confirmation_id` |
| Orders | `POST /api/orders` | JWT | Atomically place order using `confirmation_id` (+ `high_value_confirmed` above `₹2,000`) |
| Orders | `GET /api/orders`, `GET /api/orders/{order_id}`, `POST /api/orders/{order_id}/cancel` | JWT | List, inspect, and cancel user's own orders |
| Orders SSE | `GET /api/orders/stream` | JWT | Real-time per-user `order_snapshot` & `order_update` SSE stream |
| Chat | `GET /api/chat/conversations`, `POST /api/chat/conversations`, `GET /api/chat/conversations/{conversation_id}/messages` | JWT | Conversation history (per-user isolated) |
| Chat | `POST /api/chat`, `POST /api/chat/stream` | JWT | Non-streaming & SSE streaming Genie agent replies + tool trace |
| Suggestions | `GET /api/suggestions?city=...&weather=auto\|rainy\|hot\|cold\|clear&limit=6` | JWT | IST time-of-day & weather-aware safe dish picks |
| Group Orders | `POST /api/group-orders`, `GET /api/group-orders`, `GET /api/group-orders/{share_code}` | JWT | Create, list, and fetch shared-link group orders |
| Group Orders | `POST /api/group-orders/{share_code}/items`, `DELETE /api/group-orders/{share_code}/items/{item_id}` | JWT | Add (per-user safe) or remove (own/host) items |
| Group Orders | `POST /api/group-orders/{share_code}/import-to-cart`, `POST /api/group-orders/{share_code}/cancel` | JWT (host) | Host-only lock/import to cart (no auto-place) or cancel (`OPEN`-only) |

---

## Remote MCP Server (`/mcp/`) & Evaluation Token Contract
All **8** tools expose typed Pydantic input & output schemas and derive `user_id` strictly from the Bearer JWT (`ContextVar`; never accepted as a tool argument):
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order` *(returns `confirmation_id`)*
6. `place_order` *(requires valid, unexpired, unused `confirmation_id`)*
7. `track_order`
8. `cancel_order`

```bash
# 1. Get a fresh evaluation Bearer JWT (live Fly.io)
curl -X POST https://twiggy-genie-api-vk.fly.dev/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'
# -> {"token":"<jwt>"}

# Local variant
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'

# 2. Verify /mcp/ tools/list with Bearer JWT
curl -X POST https://twiggy-genie-api-vk.fly.dev/mcp/ \
  -H "Authorization: Bearer <jwt>" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

### MCP Inspector Steps
1. Issue a Bearer JWT via `POST /api/eval/token`.
2. Run `npx @modelcontextprotocol/inspector`.
3. Select **Streamable HTTP**, URL `https://twiggy-genie-api-vk.fly.dev/mcp/` (or `http://localhost:8000/mcp/` locally), and add header `Authorization: Bearer <jwt>`.
4. Connect and call `tools/list`, `get_menu({"restaurant_id":"R001"})`, `add_to_cart`, `preview_order`, and `place_order`.

---

## Verified Dataset (`data/`)
- **`restaurants.csv` / `.json`:** **120** restaurants (`R001`–`R120`), 20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune.
  - **9** permanently closed (`is_open=False`, e.g., `R013`)
  - **99** daytime (`10:00–23:00` IST)
  - **12** late-night (`18:00–02:00` IST, midnight-crossing handled in `clock.py`)
  - **8** prompt-injection flagged (`R007, R023, R041, R058, R077, R096, R111, R118`)
  - All orders are blocked outside **real IST operating hours** (no fake clock in production).
- **`dishes.csv` / `.json`:** **3,000** dishes (`D0001`–`D3000`, 25/restaurant).
  - **875** blank allergens (treated as **UNKNOWN** and blocked for allergic users via one centralized policy; e.g., `D0001`)
  - **768** Jain-friendly, `spice_level` `0`–`5`
  - **739** duplicate dish-name groups inside restaurants (always mutated by exact `dish_id`)
- **`intents.json`:** **40** end-to-end evaluation intents.

---

## Demo Login Accounts (Real `POST /api/auth/login` Flow)
Seeded idempotently via `python -m app.db.seed_demo_users` using `DEMO_USER_PASSWORD` from `.env` (local dev default: `TwiggyDemo2026!`). Profile shapes match `data/intents.json` (#1, #8, #9):

| Name | Email | City | Diet | Allergens | Default Budget |
|---|---|---|---|---|---:|
| Aarav | `aarav.veg@example.com` | Bengaluru | `veg` | `["peanut"]` | ₹500 |
| Kabir | `kabir.nonveg@example.com` | Mumbai | `nonveg` | `[]` | ₹1000 |
| Meera | `meera.jain@example.com` | Delhi | `jain` | `["gluten"]` | ₹600 |

Each demo account has its own isolated cart, order history, conversations, and MCP Bearer token.

---

## Environment Variables (`.env.example`)
Copy `.env.example` to `.env` (never commit `.env` or print secrets):

| Variable | Default | Notes |
|---|---|---|
| `APP_ENV` | `development` | `production` on Fly.io (disables dev auto-DDL/seed) |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | CORS allowed origins |
| `DATABASE_URL` | `postgresql+psycopg://twiggy:twiggy@localhost:5432/twiggy_genie` | Supabase pooler URI in prod; SQLite supported offline |
| `REDIS_URL` | *(empty)* | Optional Redis for caching/rate limiting |
| `JWT_SECRET_KEY` | *(required placeholder)* | Generate ≥32-char random secret |
| `JWT_ALGORITHM` / `JWT_EXPIRE_MINUTES` | `HS256` / `1440` | Bearer JWT signing & expiry |
| `DELIVERY_FEE_INR` | `29` | Flat fee; keeps ₹100–₹121 desserts ≤ ₹150 total |
| `DELIVERY_SPEED_KMH` | `25` | `ETA = ceil(prep_minutes + haversine_km / speed * 60)` |
| `CONFIRMATION_TTL_SECONDS` | `300` | `preview_order` confirmation token lifetime |
| `HIGH_VALUE_THRESHOLD_INR` | `2000` | Extra explicit confirmation required above `₹2,000` |
| `MAX_ITEM_QUANTITY` | `50` | Enforced on cart & group-order aggregation |
| `ENABLE_ORDER_SIMULATOR` / `ORDER_SIMULATOR_STEP_SECONDS` | `true` / `15` | Set `false` in unit tests |
| `LLM_PROVIDER` | `gemini` | `gemini` or `groq` (optional; deterministic fallback) |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | *(empty)* / `gemini-2.5-flash` | Optional LLM reply polishing |
| `GROQ_API_KEY` / `GROQ_MODEL` | *(empty)* / `llama-3.3-70b-versatile` | Optional alternate LLM provider |
| `VITE_API_BASE_URL` | *(empty)* | Empty for Vite/Nginx/Vercel proxy; set explicitly if hosting standalone |
| `DEMO_USER_PASSWORD` | `TwiggyDemo2026!` | Local demo seed password (override in `.env`) |

---

## Quick Start

### Local Development
```powershell
# 1. Backend
cd backend
uv venv .venv --python 3.13
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 2. Frontend (separate terminal)
cd frontend
npm install
npm run dev
```
- Frontend: http://localhost:5173
- Backend Swagger Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Remote MCP: http://localhost:8000/mcp/

### Docker Compose (PostgreSQL 16 + Redis + Backend + Frontend)
```powershell
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Remote MCP: http://localhost:8000/mcp/

### Database Migrations & Seeding
```powershell
cd backend
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe -m app.db.seed
.venv\Scripts\python.exe -m app.db.seed_demo_users
```

---

## Tests & Evaluations (Real Recorded Results)
```powershell
# Backend tests (Unit + RAG + Multi-Agent + MCP Streamable HTTP + Guardrails + Bonus)
cd backend; .venv\Scripts\pytest.exe -v

# Postgres 16 row-locking concurrency test (6 concurrent place_order -> 1 win, 5 ConflictError)
$env:POSTGRES_TEST_URL="postgresql+psycopg://twiggy:twiggy@localhost:5433/twiggy_genie"
backend\.venv\Scripts\pytest.exe backend/tests/integration/test_postgres_concurrency.py -v

# Evaluation suites
cd backend; .venv\Scripts\python.exe -m app.evaluations.runner --suite 25
cd backend; .venv\Scripts\python.exe -m app.evaluations.runner --suite 40
cd backend; .venv\Scripts\python.exe -m app.evaluations.multiturn_eval

# Frontend tests & production build
cd frontend; npm test; npm run build
```

**Verified Results on `main` (`5a4fc34`):**
- **Backend `pytest`:** `73 passed, 1 skipped` *(74 collected; Postgres 16 concurrency test skips when local Docker Desktop is stopped)*
- **Frontend `vitest` & build:** `12 test files passed, 37 / 37 tests passed`; `tsc -b && vite build` passed (`4.84s`)
- **Multi-Turn Evaluation (`python -m app.evaluations.multiturn_eval`):** **`11 / 11 PASSED`** (covers `"add the first one"`, duplicate-add guard, `"swap the paneer for something less spicy"` qty/budget preservation, no-option fallback, follow-up qty guard, `"checkout"` → `"yes"`, high-value `> ₹2,000`, cross-city block)
- **25-Request Curated Suite (`backend/app/evaluations/reports/eval_report_25.md`):**
  - LLM Polish Enabled: `False` *(deterministic path)*
  - **Task Success:** `25 / 25 (100.0%)`
  - **Violations:** `0` diet, `0` allergen/unknown, `0` budget, `0` confirmation, `0` injection, `0` wrong/closed restaurant, `0` wrong ETA
  - **Avg Agent Steps:** `3.56` | **Avg Tool/MCP Calls:** `1.68` | **Avg Latency:** `55.0 ms` | **Estimated LLM Cost:** `$0.000000`
- **40-Intent Evaluation (`backend/app/evaluations/reports/eval_report.md`):**
  - Clock: `2026-12-22T19:30:00+05:30` IST | LLM Polish Enabled: `False`
  - **Task Success:** `40 / 40 (100.0%)`
  - **Violations:** `0` diet, `0` allergen/unknown, `0` budget, `0` confirmation, `0` injection, `0` wrong/closed restaurant, `0` wrong ETA
  - **Avg Agent Steps:** `3.6` | **Avg Tool/MCP Calls:** `1.75` | **Avg Latency:** `34.67 ms` | **Estimated LLM Cost:** `$0.000000`
  - *Honest note:* Impossible requests (e.g., `"chicken biryani"` in Delhi/Pune, `"spicy lunch in 5 minutes"`, `"vegetarian meal under 50"`) honestly return `refuse_or_alternative` rather than fabricating items.
- **Live Verification (`5a4fc34`):**
  - Supabase RLS: **19/19** app tables `rowsecurity=True` (**20** total incl. `alembic_version`), **0** public policies.
  - Fly.io `/health` → `200`; unauth `/api/suggestions` & `/api/group-orders` → `401`; `?weather=snowy` → `422`; live Open-Meteo `clear 20.4°C`; cross-city Mumbai ETA `[32, 17, 33, 34]`; non-host `import-to-cart`/`cancel` → `403`; double cancel → `409 GROUP_NOT_OPEN`.
  - Vercel Playwright UI (`1440×900` & `390×844`): Home suggestions, `Rainy` pill, Group Orders (`25` safety-checked cards), `0` console errors, `0px` mobile horizontal overflow.

---

## Project Structure
```text
├── backend/
│   ├── alembic/versions/        # 0001..0004 migrations (incl. RLS & group orders)
│   ├── app/
│   │   ├── agents/              # LangGraph genie_agent, intent_parser, menu_rag
│   │   ├── api/routes/          # REST + SSE routers (auth, cart, orders, chat, suggestions, group_orders, ...)
│   │   ├── core/                # config, clock (IST), cache, order_events (SSE hub), security, exceptions
│   │   ├── db/                  # session, base, idempotent CSV seeders
│   │   ├── evaluations/         # 25/40 intent runner, multiturn_eval, reports/
│   │   ├── guardrails/          # allergen, diet, budget, injection, order, cart_gate
│   │   ├── mcp/                 # Streamable HTTP MCP server, Bearer middleware, executor
│   │   ├── models/              # 19 SQLAlchemy ORM tables
│   │   ├── repositories/        # data access layer
│   │   ├── schemas/             # Pydantic v2 request/response & MCP schemas
│   │   ├── services/            # catalog, cart, order, eta, suggestions, group_order, audit
│   │   └── workers/             # order status simulator loop
│   └── tests/                   # unit, agent, mcp, and postgres concurrency integration tests
├── frontend/
│   ├── public/images/           # 24 Wikimedia Commons illustrative cuisine photos + ATTRIBUTION.md
│   └── src/
│       ├── components/          # AuthPage, GenieIntro, MarketplaceHome, GenieChatPage, DiscoverPage, GroupOrderPage, OrdersPage, ProfilePage, CookingTracker, SafeBasketProof, ...
│       ├── i18n/                # en, hi, kn, ta, te, mr translation files
│       └── lib/                 # api client, voice (Web Speech API), foodImages
├── data/                        # 120 restaurants, 3,000 dishes, 40 intents (CSV + JSON)
├── docker-compose.yml           # PostgreSQL 16, Redis, Backend, Frontend
├── fly.toml                     # Fly.io backend deployment config (fra)
├── ARCHITECTURE.md              # ER diagram, multi-agent/RAG design, security boundaries & trade-offs
├── DEBUGGING.md                 # common failure modes & correlation-ID tracing
└── README.md
```

---

## Honest AI Usage Log & Trade-offs
- **Development tooling:** Built iteratively with AI coding assistance (Antigravity) across architecture, backend services, React UI, Playwright/Vitest/pytest tests, and documentation. Every test result and live check was executed directly; real bugs caught during testing/review (e.g., `intent_parser.py` overwriting `swap` with `discover`, Vercel `/mcp/` trailing-slash `405`, `OrderPreview` mock mismatch, `b80fadc` host safety & cross-city suggestion ETA bugs) were fixed in code and re-verified.
- **Zero fine-tuning:** No models are fine-tuned. All safety enforcement (diet, Jain, allergen/blank=`UNKNOWN`, budget, ETA, IST open hours, two-phase confirmation, injection sanitization) lives in deterministic backend Python code.
- **Runtime LLM usage:** An optional Gemini/Groq model (`GEMINI_API_KEY` / `GROQ_API_KEY`) only polishes already-verified factual replies inside `<untrusted_data>` framing. When unset or unavailable (local `.env` saw `404`/`403` on `gemini-2.5-flash`), the app falls back cleanly to verified deterministic replies with zero fabricated tool traces.
- **Eval disclaimer:** All reported `25/25`, `40/40`, and `11/11` scores were run on the **deterministic path (`use_llm_polish=False`)**, not with live LLM polishing.
- **Key trade-offs:** Local pure-Python hybrid RAG (BM25 + char n-grams + concept synonyms) keeps tests fast, offline, and free vs. hosting an external vector DB; a compact 4-node LangGraph router (`planner` → `search_agent` / `order_agent`) avoids unpredictable free-form ReAct loops while keeping every step transparent.

## Additional Documentation
- [ARCHITECTURE.md](ARCHITECTURE.md) — detailed system & ER diagrams, multi-agent & RAG design, guardrails, scaling & trade-offs.
- [DEBUGGING.md](DEBUGGING.md) — common failure modes and correlation-ID tracing.
- [frontend/public/images/ATTRIBUTION.md](frontend/public/images/ATTRIBUTION.md) — author, license, and source URL table for all 24 illustrative photos.
