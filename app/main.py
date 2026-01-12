from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST, Counter, Histogram
import os
from app.services.limiter import InMemoryRateLimiter
from app.core.config import settings

app = FastAPI(title="Rate Limiter Learning Project")

# Metrics
RATE_LIMIT_HITS = Counter("rate_limit_hits_total", "Total requests allowed")
RATE_LIMIT_BLOCKS = Counter("rate_limit_blocks_total", "Total requests blocked")

# Global Limiter: 1 request per second, burst of 5
limiter = InMemoryRateLimiter(rate=1.0, capacity=5.0)

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

# --- Phase 2: Redis Limiter ---
from app.services.redis_limiter import RedisRateLimiter

# Initialize with settings
redis_limiter = RedisRateLimiter(
    settings.REDIS_URL, 
    rate=settings.DEFAULT_RATE, 
    capacity=settings.DEFAULT_CAPACITY,
    fail_open=settings.FAIL_OPEN_ON_REDIS_ERROR
)

@app.post("/check-limit-redis")
def check_limit_redis(user_id: str):
    """
    Check limit using Redis.
    """
    try:
        allowed = redis_limiter.allow_request(user_id)
        
        if allowed:
            RATE_LIMIT_HITS.inc()
            return {"status": "allowed", "user_id": user_id, "backend": "redis"}
        else:
            RATE_LIMIT_BLOCKS.inc()
            raise HTTPException(status_code=429, detail="Too Many Requests (Redis)")
            
    except HTTPException:
        raise
    except Exception as e:
        # Fallback for unexpected errors
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/browser-test")
def browser_test_limit(user_id: str = "browser_user"):
    """
    Same as check_limit_redis but allows GET for easy Browser verification.
    """
    return check_limit_redis(user_id)

@app.api_route("/{path_name:path}", methods=["GET"])
def proxy_all(path_name: str, request: Request, user_id: str = "guest_user"):
    """
    Wildcard Proxy: Forwards EVERYTHING to the Netlify Portfolio.
    This allows assets (CSS, JS, Images) to load correctly.
    """
    # 1. Skip Proxy for our own internal endpoints (redundant if placed last, but safe)
    if path_name in ["health", "metrics", "check-limit", "docs", "openapi.json", "browser-test"]:
        return {"error": "Internal Endpoint Conflict"}

    # 2. Check Rate Limit
    # We only limit the MAIN page load, not every asset, to simulate a "Page View" limit.
    # If path_name is empty or index.html, check limit.
    if path_name == "" or path_name == "visit-portfolio" or path_name == "index.html":
        try:
            limit_response = check_limit_redis(user_id)
        except HTTPException as e:
            if e.status_code == 429:
                return Response(content="""
                    <html>
                        <body style="background-color: #1a1a1a; color: #ff4444; font-family: sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh;">
                            <div style="text-align: center;">
                                <h1 style="font-size: 4rem;">429</h1>
                                <h2>Too Many Requests</h2>
                                <p>Rate Limit Exceeded.</p>
                            </div>
                        </body>
                    </html>
                """, status_code=429, media_type="text/html")
            raise e

    # 3. Proxy to Netlify
    import requests
    target_base = "https://akash-g-18.netlify.app/"
    
    # Handle "visit-portfolio" as alias for root
    if path_name == "visit-portfolio":
        path_name = ""
        
    target_url = target_base + path_name
    
    try:
        resp = requests.get(target_url)
        # Pass through the content type (css, js, html)
        content_type = resp.headers.get("Content-Type", "text/plain")
        return Response(content=resp.content, media_type=content_type, status_code=resp.status_code)
    except Exception as e:
         return Response(content=f"Proxy Error: {e}", status_code=502)
