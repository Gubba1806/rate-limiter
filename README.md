# Rate Limiter Service

A production-grade Rate Limiter project enabling the study of distributed systems, concurrency, and API scalability.

## Architecture
The system is built in **4 Phases** to isolate complexity:

### Phase 1: Single Node (In-Memory)
**Status**: `Complete`
- **Algorithm**: Token Bucket.
- **Storage**: In-Memory (Python `dict`).
- **Concurrency**: Thread-safe using `threading.Lock`.
- **Tradeoff**: Fast but state is lost on restart; limits are per-process (not distributed).

#### How it Works
1. Each user has a "Bucket" of tokens.
2. Tokens refill at a fixed `rate` (tokens/sec).
3. Max tokens capped at `capacity` (burst size).
4. Each request consumes 1 token.
5. If tokens < 1, request is denied (HTTP 429).

### Phase 2: Redis Backed (Distributed)
**Status**: `Complete`
- **Architecture**: `App (x3) -> Redis` via Atomic Lua Scripts.
- **Problem Solved**: Locks don't work across multiple processes. Lua ensures atomicity on the DB side.

### Phase 3: Distributed System
**Status**: `Complete`
- **Components**: Nginx (Load Balancer) -> FastAPI Replicas -> Redis.
- **Verification**: `tests/load_test_distributed.py` sends parallel requests.
    - **Result**: 10 requests sent. 5 Allowed, 5 Blocked. (Capacity=5).
    - Even though requests hit different app instances, they share the same Redis counter.

### Phase 4: Production Hardening
**Status**: `Complete`
- **Configuration**: Managed via `pydantic-settings` (Env vars).
- **Observability**: Prometheus metrics exposed at `/metrics`.
    - `rate_limit_hits_total`
    - `rate_limit_blocks_total`
- **Resilience**: Redis Circuit Breaker configured to **Fail Open** (allow traffic) if Redis is down, prioritizing availability over strict limiting.

## Trade-offs & Lessons
1. **In-Memory vs. Redis**:
    - *In-Memory* is ultra-fast (< 1ms) but doesn't scale.
    - *Redis* adds network latency (~5-10ms) but allows distributed consistency.
2. **Atomicity**:
    - Without Lua, we'd need complex distributed locks (`Redlock`).
    - With Lua, we get atomicity "for free" within the Redis single thread.
3. **Fail Open vs. Closed**:
    - We chose *Fail Open*. If the rate limiter breaks, we don't want to take down the main application.

