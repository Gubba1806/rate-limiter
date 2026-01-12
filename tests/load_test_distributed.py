import requests
import concurrent.futures
import time

URL = "http://localhost/check-limit-redis"
USER_ID = "load_test_user_final"

import sys

# Global session to reuse connections (keep-alive)
session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=50, pool_maxsize=50)
session.mount('http://', adapter)

def make_request(i):
    try:
        resp = session.post(f"{URL}?user_id={USER_ID}", timeout=2)
        if resp.status_code == 500:
             return f"SERVER_ERR: {resp.text}"
        return resp.status_code
    except Exception as e:
        return f"ERR: {type(e).__name__}: {e}"

def run_load_test():
    # 1. Clear state (optional, or just use new user)
    # 2. Send 10 requests in parallel (reduced for debug)
    print(f"Sending 10 requests to {URL}...")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(make_request, i) for i in range(10)]
        results = [f.result() for f in futures]
    
    print(f"Raw Results: {results}")

    success = results.count(200)
    blocked = results.count(429)
    # Count anything not int as error
    errors = len([r for r in results if isinstance(r, str)])
    
    print(f"Results: Success={success}, Blocked={blocked}, Errors={errors}")
    
    # Strictly we expect 5 allowed (capacity) + maybe 1 if refill happened (very fast)
    # Total requests = 10.
    if 5 <= success <= 7 and blocked >= 3:
        print("PASS: Distributed rate limit enforced successfully!")
    else:
        print("FAIL: Rate limit leaking or too strict.")

if __name__ == "__main__":
    run_load_test()
