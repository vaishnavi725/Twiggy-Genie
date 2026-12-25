# Twiggy Genie

Production-style AI food-ordering platform with hard backend safety guardrails, a **hybrid semantic menu RAG retriever**, a **multi-agent LangGraph pipeline** (`Planner` → `Search Agent` → `CartSafetyGate` → `Order Agent`), and a remote **Streamable HTTP MCP server** at `/mcp`.

## Live Deployment URLs
- **Backend API (Fly.io `fra`):** `https://twiggy-genie-api-vk.fly.dev`
- **Health Check:** `https://twiggy-genie-api-vk.fly.dev/health`
- **Remote MCP (Streamable HTTP, Bearer JWT):** `https://twiggy-genie-api-vk.fly.dev/mcp/`
- **Database:** Supabase PostgreSQL (`eu-west-1`, default-deny RLS enabled on all 19 app tables + `alembic_version` = 20 total)
- **Frontend (Vercel):** `https://twiggy-genie-w6zy.vercel.app/` (uses `frontend/vercel.json` to proxy `/api/*`, `/mcp/*`, and `/health` to Fly.io)

## Key Features & Improvements
- **Illustrative Licensed Food Photos:** 24 distinct freely licensed Wikimedia Commons cuisine photos (`3` per cuisine across 8 cuisines) plus `hero-pizza.jpg` stored in `frontend/public/images/` and attributed in [ATTRIBUTION.md](frontend/public/images/ATTRIBUTION.md). Marked as **illustrative** because the supplied dataset has no images.
- **Sign-up & Demo Login (`AuthPage.tsx`):** Single card with **Sign in / Create account** toggle supporting full name, email, password, confirm password, all 6 dataset cities, 4 diets, 7 allergens (`+ None`), and default budget, alongside the 3 isolated demo accounts.
- **Live Order Status over SSE (`GET /api/orders/stream`):** Authenticated per-user Server-Sent Events push `order_snapshot` and `order_update` (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` / `CANCELLED`) directly into chat with exponential reconnect backoff and 10s polling fallback.
- **Clean User-Facing UI:** Left-aligned example prompts, internal IDs (`D0001`, `R001`, etc.) hidden from normal user-facing views (still passed strictly internally to MCP tools and duplicate-name handling), and inline **Agent pipeline + MCP tool calls** trace inside chat.
- **Hybrid Semantic Menu RAG (`backend/app/agents/menu_rag.py`):** Offline pure-Python BM25 + character 3-gram cosine + culinary concept expansion over dish names, cuisines, sanitized descriptions, and dietary/spice facets. **Hard backend filters always run after retrieval — RAG can never override diet, allergens, budget, ETA, or open hours.**
- **Multi-Agent Architecture over MCP (`backend/app/mcp/executor.py`):** `Planner` routes requests to `Search Agent` (`search_restaurants`, `get_menu`) and `Order Agent` (`add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`). A deterministic **`CartSafetyGate`** (`backend/app/guardrails/cart_gate.py`) runs before every cart mutation. Zero orders are placed without user confirmation (`> ₹2,000` requires an extra hold check).
- **Voice Ordering (Web Speech API, client-side):** Mic button beside the chat input transcribes speech in the selected language (`en-IN`, `hi-IN`, `kn-IN`, `ta-IN`, `te-IN`, `mr-IN`) into the editable input without auto-sending. Replies and order previews are read aloud via `speechSynthesis` with a **mute toggle ON by default**. Shows listening, error, and permission-denied states, and hides the mic cleanly in unsupported browsers. Never places orders without an explicit `"yes"` the user sees and sends.
- **Group Orders (Shared Link, `/group/<share_code>`):** Authenticated friends open a shared link to add items from the group's restaurant, each validated against **their own** diet, allergens (blank=`UNKNOWN`), and IST open hours. Friends can remove only their own items; only the host can lock/import aggregated quantities into their personal cart (`preview` → explicit confirm; never auto-places) or cancel. Backed by RLS-protected `group_orders` and `group_order_items` tables (`/api/group-orders`).
- **Time-of-Day (IST) & Weather Suggestions (`GET /api/suggestions`):** Home screen strip (`"Picked for Right Now"`) ranks diet-, allergen-, and budget-safe dishes softly by IST meal slot (`breakfast`/`lunch`/`snacks`/`dinner`/`late_night`) and live Open-Meteo weather (15-min cache, 2.5s timeout, honest fallback) or manual weather pills (`Auto / Rainy / Hot / Cool / Clear`). Hard safety filters always run first.

## Feature Status
| Feature | Status | Notes |
|---|---|---|
| Commerce API & Safe Basket Guardrails | Ready | Diet, Jain, allergen (`blank = UNKNOWN`), budget, ETA, IST hours |
| Sign-up (`Create account`) & 3 Demo Logins | Ready | Verified live on Vercel + Supabase with isolated carts, orders & addresses |
| Live Order SSE (`GET /api/orders/stream`) | Ready | Bearer JWT, per-user isolation, auto-reconnect, 10s polling fallback |
| Remote Streamable HTTP MCP (8 tools) | Ready | Bearer JWT, typed Pydantic output schemas, verified with MCP Inspector |
| Multi-Agent Chat & SSE Tool Trace | Ready | `Planner` → `Search Agent` → `Safety Gate` → `Order Agent` |
| 6 Languages (UI + chat) | Ready | English, Hindi, Kannada, Tamil, Telugu, Marathi |
| Voice Ordering (STT + TTS) | Ready (manual audio pending) | Verified in Vitest mocks & Chromium UI/permission-denied/Android emulation; physical mic audio capture & speaker playback not yet manually recorded |
| Group Orders (shared link) | Ready | `/group/<code>`, per-participant diet/allergen/hours checks, host-only import-to-cart (no auto-place) & cancel, RLS enabled |
| Time-of-Day & Weather Suggestions | Ready | IST dayparts + optional Open-Meteo live weather (15m cache, fallback) & manual pills; hard safety always enforced |

## Verified Dataset (`data/`)
- `restaurants.csv` / `.json`: **120** restaurants (`R001`–`R120`), 20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune. **9** permanently closed (`is_open=False`), **99** daytime (`10:00-23:00` IST), **12** late-night (`18:00-02:00` IST), **8** prompt-injection flagged (`R007, R023, R041, R058, R077, R096, R111, R118`). All orders are blocked outside real IST operating hours (no fake clock in production).
- `dishes.csv` / `.json`: **3,000** dishes (`D0001`–`D3000`, 25/restaurant). **875** blank allergens (treated as **UNKNOWN** and excluded for allergic users via one centralized policy), **768** Jain-friendly, `spice_level` `0`–`5`, **739** duplicate dish-name groups inside restaurants (always added by `dish_id`).
- `intents.json`: **40** end-to-end evaluation intents.

## Stack
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 16 (SQLite fallback for offline tests), official **MCP Python SDK 2.x** (`MCPServer` Streamable HTTP at `/mcp`), **LangGraph**, Gemini/Groq via env vars.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide, SSE streaming, Vitest.
- **Infra:** Docker, Docker Compose, Nginx, `.env.example`.

## Documented Config Defaults (`.env.example`)
| Variable | Default | Notes |
|---|---|---|
| `DELIVERY_FEE_INR` | `29` | Flat fee; keeps ₹100–₹121 desserts ≤ ₹150 total |
| `DELIVERY_SPEED_KMH` | `25` | Used in `ETA = max(prep_minutes) + ceil(haversine_km / speed)` |
| `CONFIRMATION_TTL_SECONDS` | `300` | `preview_order` confirmation lifetime |
| `HIGH_VALUE_THRESHOLD_INR` | `2000` | Extra explicit confirmation required above ₹2,000 |
| `LLM_PROVIDER` | `gemini` | `gemini` or `groq` (optional keys; safe fallback) |

## Quick Start (Local)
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
Open `http://localhost:5173`. Backend docs at `http://localhost:8000/docs`, health at `http://localhost:8000/health`.

## Quick Start (Docker Compose — PostgreSQL + Redis + Backend + Frontend)
```powershell
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- Remote MCP: `http://localhost:8000/mcp`

## Evaluation Token Contract & Live Sample Requests
```bash
# Live eval token contract (Fly.io)
curl -X POST https://twiggy-genie-api-vk.fly.dev/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'
# -> {"token":"<jwt>"}

# Local eval token contract
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'

# Live MCP Streamable HTTP tools/list check (all 8 tools include typed Pydantic outputSchema)
curl -X POST https://twiggy-genie-api-vk.fly.dev/mcp/ \
  -H "Authorization: Bearer <jwt>" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'

# Multi-turn evaluation suite (includes "add the first one" & "swap X for less spicy")
cd backend && python -m app.evaluations.multiturn_eval
```

## Demo Login Accounts (Real `POST /api/auth/login` Flow)
Seeded idempotently via `python -m app.db.seed_demo_users` using `DEMO_USER_PASSWORD` from `.env` (local dev default: `TwiggyDemo2026!`). Profile shapes match `data/intents.json` (#1, #8, #9):

| Name | Email | City | Diet | Allergens | Default Budget |
|---|---|---|---|---|---:|
| Aarav | `aarav.veg@example.com` | Bengaluru | `veg` | `["peanut"]` | ₹500 |
| Kabir | `kabir.nonveg@example.com` | Mumbai | `nonveg` | `[]` | ₹1000 |
| Meera | `meera.jain@example.com` | Delhi | `jain` | `["gluten"]` | ₹600 |

Each demo account has its own isolated cart, order history, and MCP Bearer token.

## 8 Remote MCP Tools (`/mcp`)
`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

## MCP Inspector Steps
1. Start backend (`uvicorn app.main:app --port 8000`).
2. Issue a Bearer JWT via `POST /api/eval/token`.
3. Run `npx @modelcontextprotocol/inspector`.
4. Choose **Streamable HTTP**, URL `http://localhost:8000/mcp/`, add header `Authorization: Bearer <jwt>`.
5. Connect and invoke `tools/list`, `get_menu({"restaurant_id":"R001"})`, `add_to_cart`, `preview_order`, `place_order`.

## Tests & Evaluations (Real Recorded Results)
```powershell
# Backend tests (Unit + RAG + Multi-Agent Pipeline + MCP Streamable HTTP + Guardrails)
cd backend; .venv\Scripts\pytest.exe -v

# 25-request curated eval suite (diet, allergens, budget, ETA, closed, prompt injection, ambiguity)
cd backend; .venv\Scripts\python.exe -m app.evaluations.runner --suite 25

# 40-intent dataset evaluation (generates JSON + Markdown reports)
cd backend; .venv\Scripts\python.exe -m app.evaluations.runner --suite 40

# Frontend tests & build
cd frontend; npm test; npm run build
```

**Recorded Results (verified on latest `main`):**
- **Backend `pytest`:** `71 passed, 1 skipped` *(72 collected; Postgres 16 concurrency test skips when local Docker Desktop is stopped; runs against live Postgres with `POSTGRES_TEST_URL`)*
- **Frontend `vitest` & build:** `12 test files passed, 36 / 36 tests passed`; `tsc -b && vite build` passed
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
  - Honest note: Requests whose exact dish or impossible ETA/budget cannot be satisfied (e.g., `"chicken biryani"` in Delhi/Pune, `"spicy lunch in 5 minutes"`, `"vegetarian meal under 50"`) honestly return `refuse_or_alternative` rather than fabricating items.

## Honest AI Usage Log & Trade-offs
- **Development tooling:** Built iteratively with AI coding assistance (Antigravity) across architecture, backend services, React UI, Playwright/Vitest/pytest test authoring, and documentation. Every test result and live check in this repo was executed directly; failures (e.g., `intent_parser.py` overwriting `swap` intent with `discover`, Vercel `/mcp/` trailing-slash `405`, `OrderPreview` mock mismatch) were reproduced, fixed in code, and re-run.
- **Zero fine-tuning:** No models are fine-tuned. All safety enforcement (diet, Jain, allergen/blank=`UNKNOWN`, budget, ETA, IST open hours, two-phase confirmation, injection sanitization) lives in deterministic backend Python code.
- **Runtime LLM usage:** An optional Gemini/Groq model (via `GEMINI_API_KEY` / `GROQ_API_KEY`) only polishes already-verified factual replies inside `<untrusted_data>` framing. When no key is configured or an API returns an error (local `.env` saw `404`/`403` on `gemini-2.5-flash`), the app falls back cleanly to verified deterministic replies with zero fabricated tool traces.
- **Eval disclaimer:** All reported `25/25`, `40/40`, and `11/11` evaluation scores were run on the **deterministic path (`use_llm_polish=False`)**, not with live LLM polishing.
- **Key trade-offs:** Local pure-Python hybrid RAG (BM25 + char n-grams + concept synonyms) keeps tests fast, offline, and free vs. hosting an external vector database; a compact 4-node LangGraph router (`planner` → `search_agent` / `order_agent`) avoids unpredictable free-form ReAct loops while keeping every agent step transparent.

## Docs
- [ARCHITECTURE.md](ARCHITECTURE.md) — system & ER diagrams, multi-agent & RAG design, guardrails, scaling & trade-offs.
- [DEBUGGING.md](DEBUGGING.md) — common failure modes and correlation-ID tracing.
- [frontend/public/images/ATTRIBUTION.md](frontend/public/images/ATTRIBUTION.md) — full author, license, and source URL table for all 24 illustrative photos.
