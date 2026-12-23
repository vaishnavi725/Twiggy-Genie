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
        AGENT["LangGraph GenieAgent"]
        CE["Constraint Intelligence Engine"]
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
    API --> AGENT
    MCP --> SVC
    AGENT --> CE
    AGENT --> GUARD
    AGENT --> SVC
    SVC --> GUARD
    SVC --> PG
    SIM --> PG
    API -.-> REDIS
```

## 2. Database ER Diagram (17 Tables)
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

    restaurants ||--o{ dishes : serves
    dishes ||--o{ dish_allergens : lists
    dishes ||--o{ dietary_classifications : tagged_with

    carts ||--o{ cart_items : contains
    restaurants ||--o{ carts : scoped_to
    dishes ||--o{ cart_items : referenced_by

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
7. **Injectable IST clock (`app/core/clock.py`):** Correctly evaluates `10:00-23:00` and midnight-crossing `18:00-02:00` ranges in `Asia/Kolkata`, injectable in tests via FastAPI `dependency_overrides` and `set_mcp_runtime`.

## 4. Scaling & Trade-Offs
- Stateless API + `/mcp` (`stateless_http=True`, `json_response=True`) scale horizontally behind a load balancer when backed by PostgreSQL + Redis rate limiting.
- Optional LLM polish: Gemini/Groq are invoked only to rephrase verified deterministic outputs; if keys are unset or rate-limited, Genie cleanly returns verified factual replies with zero downtime or fake traces.
- Trade-off: single-restaurant carts keep ETA computation and closed-restaurant blocking unambiguous.
