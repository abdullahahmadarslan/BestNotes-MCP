import hmac
import hashlib
import datetime
import os
from dotenv import load_dotenv

load_dotenv()

BESTNOTES_API_BASE = "https://api.bestnotes.com"
BESTNOTES_PUBLIC_KEY = os.getenv("BESTNOTES_PUBLIC_KEY", "")
BESTNOTES_PRIVATE_KEY = os.getenv("BESTNOTES_PRIVATE_KEY", "")


def generate_auth_headers() -> dict:
    """Generate fresh BestNotes auth payload. Call once per request — expires in 60s."""
    api_date = datetime.datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S UTC")
    api_signature = hmac.new(
        BESTNOTES_PRIVATE_KEY.encode("utf-8"),
        api_date.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return {
        "apiKey": BESTNOTES_PUBLIC_KEY,
        "apiDate": api_date,
        "apiSignature": api_signature,
    }
