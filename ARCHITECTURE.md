# Twiggy Genie — Architecture

## 1. System Overview
```mermaid
flowchart LR
    subgraph Client["Frontend (React + Vite + TS + Tailwind)"]
        UI["3-Pane Genie Chat / Discover / Orders / Profile"]
    end
    subgraph External["External MCP Clients"]
        INSP["MCP Inspector / Grading Harness"]
    end
    subgraph Backend["FastAPI Backend (backend/app/)"]
        API["REST Routes (/api/*)"]
        MCP["Remote Streamable HTTP MCP (/mcp)"]
        PLAN["Planner (LangGraph Router)"]
        SA["SearchAgent + HybridMenuRAG"]
        GATE["CartSafetyGate (Deterministic)"]
        OA["OrderAgent (MCPToolExecutor)"]
        GUARD["Hard Guardrails (Allergen, Diet, Budget, Injection, Order)"]
        SVC["Shared Domain Services"]
        SIM["Order Simulator Worker"]
    end
    subgraph Store["Persistence"]
        PG[("PostgreSQL 16 / SQLite dev")]
        REDIS[("Redis (Optional)")]
    end

    UI -->|REST + SSE + JWT| API
    INSP -->|Bearer JWT + JSON-RPC| MCP
    API --> SVC
    API --> PLAN
    PLAN --> SA
    PLAN --> OA
    SA --> GATE
    SA --> MCP
    SA --> GUARD
    GATE --> OA
    OA --> MCP
    MCP --> SVC
    SVC --> GUARD
    SVC --> PG
    SIM --> PG
    API -.-> REDIS
```

## 2. Database ER Diagram (19 App Tables + `alembic_version`)
```mermaid
erDiagram
    users ||--|| profiles : has
    users ||--o{ addresses : owns
    users ||--o{ preferences : configures
    users ||--o{ carts : owns
    users ||--o{ orders : places
    users ||--o{ order_confirmations : receives
    users ||--o{ conversations : starts
    users ||--o{ audit_logs : generates
    users ||--o{ group_orders : hosts

    restaurants ||--o{ dishes : serves
    restaurants ||--o{ group_orders : scopes
    dishes ||--o{ dish_allergens : lists
    dishes ||--o{ dietary_classifications : tagged_with

    carts ||--o{ cart_items : contains
    restaurants ||--o{ carts : scoped_to
    dishes ||--o{ cart_items : referenced_by

    group_orders ||--o{ group_order_items : contains
    users ||--o{ group_order_items : contributes
    dishes ||--o{ group_order_items : referenced_by

    orders ||--o{ order_items : contains
    orders ||--o{ order_status_history : tracks
    orders ||--o| order_confirmations : consumed_from
    restaurants ||--o{ orders : fulfills
    addresses ||--o{ orders : delivers_to
    dishes ||--o{ order_items : snapshot_of

    conversations ||--o{ messages : contains
```

## 3. Core Design Choices & Security Boundaries
1. **Single source of truth for safety:** Both REST endpoints, all 8 MCP tools, and the LangGraph Genie agent call the exact same domain services and `app/guardrails/*` modules. Prompts never replace backend enforcement.
2. **Blank-allergen policy (`app/guardrails/allergen.py`):** 875 dishes in `dishes.csv` (including `D0001` and 325 Jain dishes) have blank allergens. Treated as `UNKNOWN`: excluded for any user with ≥1 declared allergy, allowed with notice when a user declares none.
3. **Two-phase atomic ordering (`app/services/order_service.py`):**
   - `preview_order` runs full validation, computes exact `subtotal + delivery_fee` and Haversine ETA, and persists a cryptographically random `confirmation_id` bound to `(user_id, cart_id, cart_version, total_amount, expires_at)`.
   - `place_order` locks the confirmation and cart rows (`SELECT ... FOR UPDATE`), verifies owner, unused status, expiry, `cart_version`, high-value double confirmation (`> ₹2,000`), and **re-validates** open hours, diet, allergens, and budget before creating the order and clearing the cart in one transaction.
4. **Remote MCP Auth (`app/mcp/server.py`):** `MCPBearerAuthMiddleware` rejects missing/invalid JWTs with HTTP `401` before JSON-RPC dispatch and stores `user_id` in a `ContextVar` (tools never accept `user_id` as an argument).
5. **Fresh `MCPServer` per app instance:** `mcp 2.x` allows `StreamableHTTPSessionManager.run()` only once per instance, so `build_mcp_mount()` constructs a clean pair per `create_app()`.
6. **Prompt-injection defense (`app/guardrails/injection.py`):** All 8 flagged restaurants (`R007, R023, R041, R058, R077, R096, R111, R118`) and every other text field are sanitized and wrapped inside `<untrusted_data>` tags when passed to any LLM.
7. **Injectable IST clock (`app/core/clock.py`):** Correctly evaluates `10:00-23:00` and midnight-crossing `18:00-02:00` ranges in `Asia/Kolkata`, injectable in tests via FastAPI `dependency_overrides` and `set_mcp_runtime`. Production always uses the real IST system clock (no fake clock in production).
8. **Authenticated per-user order SSE (`app/core/order_events.py`, `GET /api/orders/stream`):** `OrderService` publishes `order_update` events to an in-process thread-safe `OrderEventHub` keyed strictly by `user_id` after every commit (`place_order`, `cancel_order`, `transition_status`). The SSE route requires a Bearer JWT, sends an initial `order_snapshot`, releases the DB session before streaming, emits `: ping` keepalives, and unsubscribes on disconnect. The frontend reconnects with backoff (`1s → 15s`) and falls back to 10s polling only while disconnected.
9. **Client-side Voice Ordering (`frontend/src/lib/voice.ts`):** Uses browser Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) and `speechSynthesis` (muted ON by default). Transcripts populate the editable input and never auto-send or auto-place orders. Zero backend or MCP changes.
10. **Group Orders (`app/services/group_order_service.py`, `app/api/routes/group_orders.py`):** Authenticated shared-link group carts (`/group/<share_code>`) backed by RLS-protected `group_orders` and `group_order_items`. Every added item is checked against **that participant's own** diet, allergens (blank=`UNKNOWN`), and IST open hours. Only the item owner or host may remove an item, and only the host may lock/import aggregated quantities into their personal cart (`preview` → explicit confirmation; never auto-places) or cancel.
11. **Contextual Suggestions (`app/services/suggestions_service.py`, `app/api/routes/suggestions.py`):** Ranks diet-, allergen-, and budget-safe dishes softly by IST meal slot (`breakfast`/`lunch`/`snacks`/`dinner`/`late_night`) and optional Open-Meteo live weather (`15m` in-memory cache, `2.5s` timeout, honest `"unavailable"` fallback) or manual weather selection. Hard safety rules always execute first and cannot be overridden.

## 4. Multi-Agent, RAG, AI Usage & Trade-Offs
1. **Multi-agent orchestration (`app/agents/genie_agent.py`):** A minimal 4-node **LangGraph** router (`planner` → `search_agent` → `order_agent`, or `END` on clarification/refusal) was chosen over a free-form ReAct loop because it is deterministic, easy to trace in the chat UI, and simple to explain in an interview.
2. **Shared MCP tool layer (`app/mcp/executor.py`):** Both agents invoke the exact 8 registered MCP tool functions in-process with `ContextVar`-scoped `user_id`, DB session (via a non-closing proxy), and injectable IST clock — eliminating duplicated tool logic and keeping `/mcp/` HTTP Bearer contracts identical.
3. **Mandatory `CartSafetyGate` (`app/guardrails/cart_gate.py`):** Every cart mutation (`add_to_cart`, quantity update, replace item) runs deterministic backend checks for quantity bounds, restaurant open hours (IST), diet, allergens (blank=`UNKNOWN`), and prompt-injection hygiene before calling cart/MCP writes.
4. **Hybrid Semantic Menu RAG (`app/agents/menu_rag.py`):** Combines BM25, char 3-gram cosine similarity, and culinary concept/synonym expansion over dish names, cuisines, sanitized descriptions, and dietary/spice facets. **Hard-filter supremacy:** RAG only contributes a soft ranking score; backend hard filters always execute and cannot be overridden.
   - *Trade-off:* Pure-Python offline retrieval avoids heavyweight ML dependencies (`numpy`/`faiss`/external vector DB) and keeps CI fast and zero-cost, at the expense of less nuanced open-domain paraphrasing than a dense embedding API.
5. **Illustrative imagery (`frontend/public/images/`):** 24 freely licensed Wikimedia Commons photos (`3` per cuisine) are stored locally with full attribution in `ATTRIBUTION.md` and marked as illustrative because the source dataset has no images.
6. **AI Usage & Zero Fine-Tuning:** No models are fine-tuned. LLMs (optional Gemini/Groq via env vars) are strictly limited to rephrasing verified factual outputs wrapped in `<untrusted_data>` tags; if unset or unavailable, Genie returns verified deterministic replies with zero hallucinated tool traces.
7. **Scaling & statelessness:** API and `/mcp` (`stateless_http=True`, `json_response=True`) scale horizontally behind a load balancer when backed by PostgreSQL + Redis rate limiting. Single-restaurant carts keep ETA computation and closed-restaurant blocking unambiguous.
