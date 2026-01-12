import time
import threading
from dataclasses import dataclass
from typing import Dict

@dataclass
class Bucket:
    tokens: float
    last_refill: float

class InMemoryRateLimiter:
    def __init__(self, rate: float, capacity: float):
        """
        :param rate: Tokens per second (refill rate)
        :param capacity: Maximum burst size (bucket capacity)
        """
        self.rate = rate
        self.capacity = capacity
        self.buckets: Dict[str, Bucket] = {}
        self.lock = threading.Lock()

    def allow_request(self, key: str, cost: int = 1) -> bool:
        with self.lock:
            now = time.time()
            
            if key not in self.buckets:
                self.buckets[key] = Bucket(tokens=self.capacity, last_refill=now)
            
            bucket = self.buckets[key]
            
            # Refill tokens
            elapsed = now - bucket.last_refill
            refill_amount = elapsed * self.rate
            bucket.tokens = min(self.capacity, bucket.tokens + refill_amount)
            bucket.last_refill = now
            
            # Check if enough tokens
            if bucket.tokens >= cost:
                bucket.tokens -= cost
                return True
            
            return False
