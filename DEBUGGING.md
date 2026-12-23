# Twiggy Genie — Debugging Guide

## Common Failures & How to Trace Them

### 1. `/mcp` returns `401 Unauthorized`
- Check header format: `Authorization: Bearer <jwt>`.
- Verify the token came from the same `JWT_SECRET_KEY` via `POST /api/auth/login` or `POST /api/eval/token`.
- Confirm the user still exists in the active DB (ephemeral SQLite test DBs reset on restart).

### 2. `StreamableHTTPSessionManager .run() can only be called once per instance`
- Fixed via `build_mcp_mount()` inside `create_app()`. Always call `create_app()` instead of reusing a global `MCPServer` instance across restarts/tests.

### 3. `ALLERGEN_UNKNOWN` when adding `D0001`
- Expected! `D0001` (Mysore Masala Dosa at `R001`) has blank allergens in `dishes.csv`. For any user with ≥1 declared allergy, `app/guardrails/allergen.py` blocks it by design. Test with a no-allergy token or a known-allergen dish (e.g. `D0003` for Jain/no-peanut/no-gluten users).

### 4. `RESTAURANT_CLOSED` during daytime or late night
- 9 restaurants have `is_open=False` (`R013, R026, R039, R052, R065, R078, R091, R104, R117`).
- 12 restaurants are `18:00-02:00` IST only (Hyderabad, Mumbai, Chennai).
- Check `GET /api/restaurants/{id}` for `open_status_reason` and the current IST time.

### 5. `CART_CHANGED` or `CONFIRMATION_EXPIRED` on `place_order`
- Every cart mutation increments `carts.version`. Call `preview_order` again after modifying the cart or after `CONFIRMATION_TTL_SECONDS` (default 300s).

### 6. `HIGH_VALUE_CONFIRMATION_REQUIRED`
- Totals strictly above `HIGH_VALUE_THRESHOLD_INR` (default ₹2,000) require passing `"high_value_confirmed": true` after showing the extra confirmation prompt.

### 7. Tracing Requests Across Logs
- Every HTTP response returns `X-Correlation-ID`. Filter structured JSON logs by `correlation_id` and query `audit_logs` by `correlation_id` for safety decisions (allergen/diet/budget/injection/confirmation events).
