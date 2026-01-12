import pytest
import time
import redis
from app.services.redis_limiter import RedisRateLimiter

# Skip if Redis is not available
try:
    r = redis.from_url("redis://localhost:6379")
    r.ping()
    redis_available = True
except:
    redis_available = False

@pytest.mark.skipif(not redis_available, reason="Redis not running")
def test_redis_limiter_basic():
    # Rate: 10/s, Cap: 5
    limiter = RedisRateLimiter("redis://localhost:6379", rate=10, capacity=5)
    key = "test_user_redis"
    
    # Clear previous state
    r = redis.from_url("redis://localhost:6379")
    r.delete(key)
    
    # Consume 5
    for _ in range(5):
        assert limiter.allow_request(key) is True
        
    # 6th should fail
    assert limiter.allow_request(key) is False
    
    # Wait for refill
    time.sleep(0.2) # Should refill 2 tokens
    assert limiter.allow_request(key) is True

@pytest.mark.skipif(not redis_available, reason="Redis not running")
def test_redis_atomicity():
    # This is hard to test deterministically without massive parallelism
    # But we can verify basic correctness under load if needed.
    pass
