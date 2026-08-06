import httpx
from auth.hmac_auth import generate_auth_headers, BESTNOTES_API_BASE

TIMEOUT = 20


def _post(path: str, payload: dict) -> dict:
    """Send authenticated POST to BestNotes. Raises on HTTP error or known API errors."""
    url = f"{BESTNOTES_API_BASE}{path}"
    body = {**generate_auth_headers(), **payload}

    response = httpx.post(url, json=body, timeout=TIMEOUT)
    response.raise_for_status()

    data = response.json()

    # Surface known BestNotes API-level errors
    message = ""
    if isinstance(data, dict):
        message = data.get("message") or data.get("data", {}).get("message", "") or ""

    if "Invalid Request Timeframe" in str(message):
        raise RuntimeError("BestNotes auth expired. Signature was not regenerated in time.")
    if "Only 10 requests" in str(message):
        raise RuntimeError("BestNotes rate limit hit (10 req/sec). Back off and retry.")

    return data
