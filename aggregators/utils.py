"""
Generic utilities shared by all BestNotes MCP tools.

Imported by every tool module for:
- Standard response envelopes  (make_success / make_error)
- Safe concurrent endpoint calls (safe_gather / run_sync / wrap_endpoint_call)
- Date normalization            (normalize_date / to_rfc2822)
- Contact response normalization (extract_contacts)
"""

import asyncio
import functools
import logging
import time
from datetime import datetime, timedelta, timezone
from email.utils import formatdate, parsedate_to_datetime
from typing import Any, Callable

log = logging.getLogger(__name__)


# ─── Response Envelopes ───────────────────────────────────────────────────────

def make_success(data: Any, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or []}


def make_error(
    message: str,
    error_code: str = "UPSTREAM_ERROR",
    warnings: list[str] | None = None,
) -> dict:
    return {"ok": False, "error": message, "error_code": error_code, "warnings": warnings or []}


# ─── Endpoint Call Wrapper ────────────────────────────────────────────────────

def wrap_endpoint_call(
    label: str,
    fn: Callable,
    *args,
    **kwargs,
) -> tuple[Any | None, str | None]:
    """
    Call a synchronous endpoint function safely.
    Returns (result, None) on success or (None, error_string) on failure.
    Retries once on BestNotes rate limit (waits 1.1s).
    """
    for attempt in range(2):
        try:
            result = fn(*args, **kwargs)
            return result, None
        except RuntimeError as e:
            msg = str(e)
            if "rate limit" in msg.lower() and attempt == 0:
                log.debug("[%s] Rate limit hit — retrying after 1.1s", label)
                time.sleep(1.1)
                continue
            return None, f"{label}: {msg}"
        except Exception as e:
            return None, f"{label}: {type(e).__name__}: {e}"
    return None, f"{label}: rate limit — retry exhausted"


# ─── Async Helpers ────────────────────────────────────────────────────────────

async def run_sync(fn: Callable, *args, **kwargs) -> Any:
    """Run a synchronous endpoint function in a thread pool (non-blocking)."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, functools.partial(fn, *args, **kwargs))


async def safe_gather(*coros) -> list[Any | Exception]:
    """
    Run async coroutines concurrently.
    Returns a list where each item is the result or the Exception raised.
    """
    return await asyncio.gather(*coros, return_exceptions=True)


# ─── Date Utilities ───────────────────────────────────────────────────────────

def normalize_date(raw: str | None) -> str | None:
    """
    Convert any BestNotes date format to YYYY-MM-DD.
    Handles: ISO 8601 with/without tz offset, RFC 2822, YYYYMMDD.
    Returns None if input is None or unparseable.
    """
    if not raw:
        return None
    raw = str(raw).strip()

    # Already YYYY-MM-DD
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        return raw

    # YYYYMMDD
    if len(raw) == 8 and raw.isdigit():
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"

    # ISO 8601 variants: 2023-05-01T14:30:00, 2023-05-01T14:30:00-0600, etc.
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            return datetime.strptime(raw[:19], fmt[:len(fmt)]).strftime("%Y-%m-%d")
        except ValueError:
            pass

    # RFC 2822
    try:
        return parsedate_to_datetime(raw).strftime("%Y-%m-%d")
    except Exception:
        pass

    return None


def days_ago_rfc2822(days: int) -> str:
    """Return an RFC 2822 datetime string for N days ago (UTC)."""
    dt = datetime.now(timezone.utc) - timedelta(days=days)
    return formatdate(dt.timestamp(), usegmt=True)


def to_rfc2822(date_str: str | None) -> str | None:
    """
    Convert ISO / YYYY-MM-DD date string to RFC 2822 format required by BestNotes.
    Pass-through if already RFC 2822. Returns None if input is None.
    Example output: "Mon, 01 Jan 2024 00:00:00 UTC"
    """
    if not date_str:
        return None
    date_str = date_str.strip()

    # Already RFC 2822 (contains a comma)
    if "," in date_str:
        return date_str

    # YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS
    for fmt, length in [("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%d", 10)]:
        try:
            dt = datetime.strptime(date_str[:length], fmt).replace(tzinfo=timezone.utc)
            return formatdate(dt.timestamp(), usegmt=True)
        except ValueError:
            pass

    return date_str  # pass through as-is if unrecognised


# ─── Contact Response Normalizer ─────────────────────────────────────────────

def extract_contacts(raw: Any) -> list[dict]:
    """
    BestNotes getContact returns contacts in different shapes depending on the
    request. This normalises all of them into a plain list[dict].
    """
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        data = raw.get("data", raw)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            contacts = data.get("contacts", [])
            if isinstance(contacts, list):
                return contacts
    return []
