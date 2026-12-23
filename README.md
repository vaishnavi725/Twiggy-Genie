# Twiggy Genie

Production-style AI food-ordering platform with hard backend safety guardrails, a **Genie Constraint Intelligence Engine**, a **LangGraph** multi-turn agent, and a remote **Streamable HTTP MCP server** at `/mcp`.

## Verified Dataset (`data/`)
- `restaurants.csv` / `.json`: **120** restaurants (`R001`–`R120`), 20 each in Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune. **9** closed (`is_open=False`), **12** late-night (`18:00-02:00` IST), **8** prompt-injection flagged (`R007, R023, R041, R058, R077, R096, R111, R118`).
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

## Evaluation Token Contract & Sample Requests
```bash
# Exact eval token contract
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'
# -> {"token":"<jwt>"}

# MCP Inspector / Streamable HTTP check
curl -X POST http://localhost:8000/mcp/ \
  -H "Authorization: Bearer <jwt>" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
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

## Tests & 40-Intent Evaluation (Real Recorded Results)
```powershell
# Backend tests (Unit + Guardrails + Constraint Engine + MCP Streamable HTTP + Genie Agent)
cd backend; .venv\Scripts\pytest.exe -v

# 40-intent end-to-end evaluation (generates JSON + Markdown reports)
cd backend; .venv\Scripts\python.exe -m app.evaluations.runner

# Frontend tests & build
cd frontend; npm test; npm run build
```

**Actual Evaluation Output (`backend/app/evaluations/reports/eval_report.md`):**
- Clock: `2026-12-22T19:30:00+05:30` IST
- LLM Polish Enabled: `False` *(no Gemini/Groq API key configured in local environment; deterministic LangGraph + Constraint Engine path ran end-to-end)*
- **Task Success:** `40 / 40 (100.0%)`
- **Violations:** `0` diet, `0` allergen/unknown, `0` budget, `0` confirmation, `0` injection, `0` wrong/closed restaurant
- **Avg Tool/MCP Calls:** `1.75` | **Avg Latency:** `38.08 ms` | **Estimated LLM Cost:** `$0.000000`
- Honest note: Intents `#15` (Delhi) and `#29` (Pune) ask for `"chicken biryani for two"` where no Hyderabadi Chicken Biryani exists in those cities; Genie honestly returned `refuse_or_alternative` with safe alternatives instead of fabricating a dish.

## Docs
- [ARCHITECTURE.md](ARCHITECTURE.md) — system & ER diagrams, guardrails, two-phase design, scaling & trade-offs.
- [DEBUGGING.md](DEBUGGING.md) — common failure modes and correlation-ID tracing.
