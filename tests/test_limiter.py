import pytest
import time
import threading
from app.services.limiter import InMemoryRateLimiter

def test_initial_capacity():
    limiter = InMemoryRateLimiter(rate=1, capacity=10)
    # Should consume 1 token
    assert limiter.allow_request("user_1") is True

def test_rate_limiting_logic():
    # Rate: 10 per second, Capacity: 2
    limiter = InMemoryRateLimiter(rate=10, capacity=2)
    
    # 1. Take first token (Tokens: 1)
    assert limiter.allow_request("user_x") is True
    
    # 2. Take second token (Tokens: 0)
    assert limiter.allow_request("user_x") is True
    
    # 3. Third request should fail immediately
    assert limiter.allow_request("user_x") is False
    
    # 4. Wait 0.1s -> Refill 1 token (Rate 10 * 0.1 = 1)
    time.sleep(0.12)  # Slight buffer
    assert limiter.allow_request("user_x") is True

def test_thread_safety():
    # Test high concurrency on a single bucket
    # Rate: 100/sec, Capacity: 1000. 
    # Try to consume 500 requests from 10 threads (50 each).
    # All should succeed if race conditions are handled.
    limiter = InMemoryRateLimiter(rate=1000, capacity=1000) # Plenty of capacity
    
    threads = []
    results = []
    
    def worker():
        for _ in range(50):
            results.append(limiter.allow_request("concurrent_user"))
            
    for _ in range(10):
        t = threading.Thread(target=worker)
        threads.append(t)
        t.start()
        
    for t in threads:
        t.join()
        
    assert all(results), "Some requests failed unexpectedly in threaded environment"
    assert len(results) == 500
