"""
Run this script to verify your BestNotes credentials are working.
Usage: python smoke_test.py
"""
import httpx
import sys
from auth.hmac_auth import generate_auth_headers, BESTNOTES_API_BASE, BESTNOTES_PUBLIC_KEY


def smoke_test():
    if not BESTNOTES_PUBLIC_KEY:
        print("[FAIL] BESTNOTES_PUBLIC_KEY is not set. Copy .env.example to .env and fill in your credentials.")
        sys.exit(1)

    url = f"{BESTNOTES_API_BASE}/api/v1/get/dataFormDefinition"
    payload = generate_auth_headers()

    print(f"Calling: POST {url}")
    print(f"apiDate: {payload['apiDate']}")

    try:
        response = httpx.post(url, json=payload, timeout=15)
    except httpx.RequestError as e:
        print(f"[FAIL] Network error: {e}")
        sys.exit(1)

    if response.status_code != 200:
        print(f"[FAIL] HTTP {response.status_code}: {response.text}")
        sys.exit(1)

    body = response.json()

    # Known BestNotes error messages
    if isinstance(body, dict):
        message = body.get("message") or body.get("data", {}).get("message", "")
        if "Invalid Request Timeframe" in str(message):
            print("[FAIL] Signature expired or system clock is off. Ensure server time is UTC-synced.")
            sys.exit(1)
        if "Only 10 requests" in str(message):
            print("[WARN] Rate limit hit. Wait a moment and retry.")
            sys.exit(1)

    print("[OK] Connection successful. BestNotes API credentials are valid.")
    forms = body.get("data", {}).get("forms", [])
    print(f"     Found {len(forms)} form definition(s) in this account.")


if __name__ == "__main__":
    smoke_test()
