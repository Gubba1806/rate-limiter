import time
import redis
from typing import Optional

class RedisRateLimiter:
    LUA_SCRIPT = """
    local key = KEYS[1]
    local rate = tonumber(ARGV[1])
    local capacity = tonumber(ARGV[2])
    local now = tonumber(ARGV[3])
    local cost = tonumber(ARGV[4])

    -- Get current state
    local last_refill = tonumber(redis.call('HGET', key, 'last_refill') or 0)
    local tokens = tonumber(redis.call('HGET', key, 'tokens') or capacity)

    -- Calculate refill
    local elapsed = 0
    if last_refill > 0 then
        elapsed = math.max(0, now - last_refill)
    end
    
    local refill = elapsed * rate
    tokens = math.min(capacity, tokens + refill)

    -- Check cost
    local allowed = 0
    if tokens >= cost then
        tokens = tokens - cost
        allowed = 1
        -- Update state only if allowed? Or always update refill?
        -- Standard token bucket: always update refill times to now only if we consume? 
        -- Actually, we should update 'last_refill' to 'now' always? 
        -- If we don't consume, we don't strictly need to save, but for accuracy we should saves tokens.
        -- Optimization: Only save if changed or allowed.
        redis.call('HSET', key, 'last_refill', now, 'tokens', tokens)
        -- Set expiry to avoid stale keys (e.g. 1 hour)
        redis.call('EXPIRE', key, 3600)
    else
        -- If denied, we can optionally save the refilled tokens so next time we don't recalculate from old time
        -- But usually good enough to simple return 0
    end

    return {allowed, tokens}
    """

    def __init__(self, redis_url: str, rate: float, capacity: float, fail_open: bool = True):
        self.redis = redis.from_url(redis_url, decode_responses=True)
        self.rate = rate
        self.capacity = capacity
        self.fail_open = fail_open
        self.script_sha = None
        self._load_script()

    def _load_script(self):
        try:
            self.script_sha = self.redis.script_load(self.LUA_SCRIPT)
        except redis.RedisError as e:
            print(f"Failed to load Lua script: {e}")
            # We retry on first request

    def allow_request(self, key: str, cost: int = 1) -> bool:
        now = time.time()
        try:
            # EvalSHA is faster, handles script caching
            if not self.script_sha:
                self._load_script()
            
            # If still no script (Redis down during init), raise error to trigger circuit breaker
            if not self.script_sha:
                 raise redis.ConnectionError("Redis unavailable for script load")

            result = self.redis.evalsha(self.script_sha, 1, key, self.rate, self.capacity, now, cost)
            return bool(result[0])
            
        except redis.RedisError as e:
            print(f"Redis Error (Circuit Breaker): {e}")
            if self.fail_open:
                return True # Allow traffic if limiter is down
            raise e
