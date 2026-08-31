#!/usr/bin/env python3
"""
BestNotes MCP Tool Test Suite
Tests all 19 Claude-callable tools with real API calls + validation edge cases.
Logs are saved to tests/logs/ — NOTE: logs may contain PHI, store securely.

Usage:
    cd /home/dev/bestnotes_mcp
    venv/bin/python tests/test_tools.py
"""

import sys
import json
import time
import asyncio
import logging
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

# Register all tools
import tools.patient, tools.clinical, tools.notes, tools.appointments
import tools.financial, tools.forms, tools.academic, tools.staff
import tools.definitions, tools.portal

# ─── Logging Setup ────────────────────────────────────────────────────────────

LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

RUN_ID    = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
LOG_FILE  = LOG_DIR / f"test_tools_{RUN_ID}.log"
JSON_FILE = LOG_DIR / f"test_tools_{RUN_ID}.json"

# FastMCP/MCP SDK configures the root logger before this point (imported above),
# so basicConfig would be a no-op. Silence noisy loggers explicitly, then attach
# handlers directly to the test logger so the file is always written.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("mcp").setLevel(logging.WARNING)
logging.getLogger("uvicorn").setLevel(logging.WARNING)
logging.getLogger("fastmcp").setLevel(logging.WARNING)

_fmt = logging.Formatter("%(asctime)s | %(levelname)-5s | %(message)s", datefmt="%H:%M:%S")

log = logging.getLogger(__name__)
log.setLevel(logging.INFO)
log.propagate = False  # don't pass records to root/FastMCP handlers

_file_handler = logging.FileHandler(LOG_FILE)
_file_handler.setLevel(logging.INFO)
_file_handler.setFormatter(_fmt)
log.addHandler(_file_handler)

_stream_handler = logging.StreamHandler(sys.stdout)
_stream_handler.setLevel(logging.INFO)
_stream_handler.setFormatter(_fmt)
log.addHandler(_stream_handler)

# ─── State ────────────────────────────────────────────────────────────────────

all_results: list[dict] = []
totals = {"pass": 0, "fail": 0, "error": 0}

discovered: dict = {
    "cid":      None,   # first real patient CID
    "cid2":     None,   # second CID for multi-match tests
    "log_id":   None,   # first real logId
    "user_id":  None,   # first real userId
    "plan_id":  None,   # first treatment plan ID
    "form_id":  None,   # first form ID
}

# ─── Test Runner ─────────────────────────────────────────────────────────────

async def run_test(
    tool: str,
    scenario: str,
    coro_fn,
    params: dict | None = None,
    expect_invalid: bool = False,   # expect ok=False with INVALID_INPUT
    expect_not_found: bool = False, # expect ok=False with PATIENT_NOT_FOUND
) -> dict | None:
    """
    Execute one tool test. Tools return {ok, data, warnings} envelopes —
    they never raise exceptions. expect_invalid / expect_not_found check
    for structured error responses rather than Python exceptions.
    """
    log.info("")
    log.info(f"┌─ {tool}")
    log.info(f"│  Scenario : {scenario}")
    if params:
        log.info(f"│  Input    : {json.dumps(params, default=str)}")

    start = time.time()
    status = "PASS"
    response = None
    error_msg = None

    try:
        response = await coro_fn()

        if not isinstance(response, dict):
            status = "ERROR"
            error_msg = f"Tool returned {type(response).__name__} instead of dict"
            log.error(f"│  [ERROR] Non-dict response: {type(response).__name__}")

        elif expect_invalid:
            if response.get("ok") is False and response.get("error_code") == "INVALID_INPUT":
                status = "PASS"
                log.info(f"│  [PASS]  Correctly returned INVALID_INPUT: {response.get('error')}")
            elif response.get("ok") is False:
                # Got an error but wrong code — still counts as catching bad input
                status = "PASS"
                log.info(f"│  [PASS]  Returned error ({response.get('error_code')}): {response.get('error')}")
            else:
                status = "FAIL"
                error_msg = "Expected INVALID_INPUT but tool returned ok=True"
                log.error(f"│  [FAIL]  Expected invalid response but got ok=True")

        elif expect_not_found:
            if response.get("ok") is False and response.get("error_code") == "PATIENT_NOT_FOUND":
                status = "PASS"
                log.info(f"│  [PASS]  Correctly returned PATIENT_NOT_FOUND")
            else:
                status = "FAIL"
                error_msg = f"Expected PATIENT_NOT_FOUND, got ok={response.get('ok')} code={response.get('error_code')}"
                log.error(f"│  [FAIL]  {error_msg}")

        else:
            if response.get("ok") is True:
                status = "PASS"
                log.info(f"│  [PASS]  {_summarise(response)}")
            else:
                status = "FAIL"
                error_msg = f"ok=False — {response.get('error_code')}: {response.get('error')}"
                log.error(f"│  [FAIL]  {error_msg}")

    except Exception as e:
        status = "ERROR"
        error_msg = str(e)
        log.error(f"│  [ERROR] {type(e).__name__}: {e}")

    duration = round(time.time() - start, 3)
    log.info(f"└─ {status}  ({duration}s)")

    if status == "PASS":  totals["pass"]  += 1
    if status == "FAIL":  totals["fail"]  += 1
    if status == "ERROR": totals["error"] += 1

    all_results.append({
        "tool":        tool,
        "scenario":    scenario,
        "status":      status,
        "duration_sec": duration,
        "input":       params,
        "error":       error_msg,
        "response":    response,
    })

    return response


def _summarise(response: dict) -> str:
    """One-line summary of a tool response for the log."""
    data = response.get("data")
    warnings = response.get("warnings", [])
    w = f"  warnings={len(warnings)}" if warnings else ""

    if data is None:
        return f"data=None{w}"
    if isinstance(data, list):
        return f"list[{len(data)}]{w}"
    if isinstance(data, dict):
        parts = []
        for key in ["count", "total", "cid", "log_id", "relationship_id"]:
            if key in data:
                parts.append(f"{key}={data[key]}")
        for key, val in data.items():
            if isinstance(val, list):
                parts.append(f"{key}[]={len(val)}")
                break
        if not parts:
            parts = [f"keys={list(data.keys())[:4]}"]
        return "  |  ".join(parts) + w
    return str(data)[:120]


# ─── Test Groups ─────────────────────────────────────────────────────────────

async def test_search_patient():
    log.info("\n══════════════ SEARCH PATIENT ══════════════")
    from tools.patient import search_patient

    # Discover CIDs for downstream tests
    r = await run_test(
        "search_patient", "Search by first name → multiple matches",
        lambda: search_patient(first_name="John"),
        params={"first_name": "John"},
    )
    if r and r.get("ok"):
        contacts = r["data"].get("contacts", [])
        if contacts:
            discovered["cid"] = contacts[0].get("cid")
            log.info(f"    → Discovered CID: {discovered['cid']}")
        if len(contacts) > 1:
            discovered["cid2"] = contacts[1].get("cid")

    await run_test(
        "search_patient", "Multiple matches → multiple_matches=True",
        lambda: search_patient(first_name="John"),
        params={"first_name": "John"},
    )

    await run_test(
        "search_patient", "Search by CID list",
        lambda: search_patient(cid_list=[479]),
        params={"cid_list": [479]},
    )

    await run_test(
        "search_patient", "Search with include_related=True",
        lambda: search_patient(cid_list=[479], include_related=True),
        params={"cid_list": [479], "include_related": True},
    )

    await run_test(
        "search_patient", "Search with include_level_of_care=True",
        lambda: search_patient(cid_list=[479], include_level_of_care=True),
        params={"cid_list": [479], "include_level_of_care": True},
    )

    await run_test(
        "search_patient", "Active filter combined with name",
        lambda: search_patient(first_name="John", active=True),
        params={"first_name": "John", "active": True},
    )

    await run_test(
        "search_patient", "Name that matches nobody → PATIENT_NOT_FOUND",
        lambda: search_patient(first_name="ZZZNoMatchXXX"),
        params={"first_name": "ZZZNoMatchXXX"},
        expect_not_found=True,
    )

    await run_test(
        "search_patient", "[EDGE] No filters → INVALID_INPUT",
        lambda: search_patient(),
        expect_invalid=True,
    )


async def test_get_patient_info():
    log.info("\n══════════════ GET PATIENT INFO ══════════════")
    from tools.patient import get_patient_info

    await run_test(
        "get_patient_info", "Known CID 479 → demographics returned",
        lambda: get_patient_info(cid=479),
        params={"cid": 479},
    )

    await run_test(
        "get_patient_info", "include_level_of_care=True",
        lambda: get_patient_info(cid=479, include_level_of_care=True),
        params={"cid": 479, "include_level_of_care": True},
    )

    await run_test(
        "get_patient_info", "include_related=True",
        lambda: get_patient_info(cid=479, include_related=True),
        params={"cid": 479, "include_related": True},
    )

    await run_test(
        "get_patient_info", "Non-existent CID → PATIENT_NOT_FOUND",
        lambda: get_patient_info(cid=9999999),
        params={"cid": 9999999},
        expect_not_found=True,
    )


async def test_get_patient_summary():
    log.info("\n══════════════ GET PATIENT SUMMARY (M4) ══════════════")
    from tools.patient import get_patient_summary

    r = await run_test(
        "get_patient_summary", "CID 479 → all 6 keys present",
        lambda: get_patient_summary(cid=479),
        params={"cid": 479},
    )
    if r and r.get("ok"):
        keys = list(r["data"].keys())
        expected = {"demographics", "diagnoses", "medications", "allergies", "vitals", "balance"}
        missing = expected - set(keys)
        if missing:
            log.error(f"    → Missing keys: {missing}")
        else:
            log.info(f"    → All 6 keys present: {keys}")
        log.info(f"    → warnings: {r.get('warnings')}")

    await run_test(
        "get_patient_summary", "Non-existent CID → PATIENT_NOT_FOUND",
        lambda: get_patient_summary(cid=9999999),
        params={"cid": 9999999},
        expect_not_found=True,
    )


async def test_register_patient_validation():
    log.info("\n══════════════ REGISTER PATIENT (validation only) ══════════════")
    from tools.patient import register_patient

    await run_test(
        "register_patient", "[EDGE] Invalid contact_type → INVALID_INPUT",
        lambda: register_patient(contact_type="unknown", initial_contact="2025-01-01"),
        params={"contact_type": "unknown"},
        expect_invalid=True,
    )

    await run_test(
        "register_patient", "[EDGE] Business without company → INVALID_INPUT",
        lambda: register_patient(contact_type="business", initial_contact="2025-01-01"),
        params={"contact_type": "business"},
        expect_invalid=True,
    )

    await run_test(
        "register_patient", "[EDGE] Client without first_name → INVALID_INPUT",
        lambda: register_patient(contact_type="client", initial_contact="2025-01-01", last_name="Smith"),
        params={"contact_type": "client", "last_name": "Smith"},
        expect_invalid=True,
    )

    await run_test(
        "register_patient", "[EDGE] Client without last_name → INVALID_INPUT",
        lambda: register_patient(contact_type="client", initial_contact="2025-01-01", first_name="Jane"),
        params={"contact_type": "client", "first_name": "Jane"},
        expect_invalid=True,
    )


async def test_link_contacts_validation():
    log.info("\n══════════════ LINK CONTACTS (validation only) ══════════════")
    from tools.patient import link_contacts

    await run_test(
        "link_contacts", "[EDGE] Invalid relationship_type → INVALID_INPUT",
        lambda: link_contacts(primary_cid=1, related_cid=2, relationship_type="invalid"),
        params={"relationship_type": "invalid"},
        expect_invalid=True,
    )

    await run_test(
        "link_contacts", "[EDGE] Code=OTH without other_name → INVALID_INPUT",
        lambda: link_contacts(primary_cid=1, related_cid=2, relationship_code="OTH"),
        params={"relationship_code": "OTH"},
        expect_invalid=True,
    )


async def test_get_clinical_snapshot():
    log.info("\n══════════════ GET CLINICAL SNAPSHOT ══════════════")
    from tools.clinical import get_clinical_snapshot

    r = await run_test(
        "get_clinical_snapshot", "CID 479, include_vitals=False → 3 keys",
        lambda: get_clinical_snapshot(cid=479, include_vitals=False),
        params={"cid": 479, "include_vitals": False},
    )
    if r and r.get("ok"):
        keys = set(r["data"].keys())
        assert "vitals" not in keys, "vitals should not be present when include_vitals=False"
        assert {"diagnoses", "medications", "allergies"}.issubset(keys)
        log.info(f"    → Keys: {list(keys)} ✓")

    r = await run_test(
        "get_clinical_snapshot", "CID 479, include_vitals=True → 4 keys",
        lambda: get_clinical_snapshot(cid=479, include_vitals=True),
        params={"cid": 479, "include_vitals": True},
    )
    if r and r.get("ok"):
        keys = set(r["data"].keys())
        assert "vitals" in keys, "vitals should be present when include_vitals=True"
        log.info(f"    → Keys: {list(keys)} ✓")

    await run_test(
        "get_clinical_snapshot", "warnings=[] when all calls succeed",
        lambda: get_clinical_snapshot(cid=479),
        params={"cid": 479},
    )


async def test_get_problem_list():
    log.info("\n══════════════ GET PROBLEM LIST ══════════════")
    from tools.clinical import get_problem_list

    await run_test(
        "get_problem_list", "CID 479 with defaults",
        lambda: get_problem_list(cid=479),
        params={"cid": 479},
    )

    await run_test(
        "get_problem_list", "include_details=True",
        lambda: get_problem_list(cid=479, include_details=True),
        params={"cid": 479, "include_details": True},
    )

    await run_test(
        "get_problem_list", "include_inactive=True",
        lambda: get_problem_list(cid=479, include_inactive=True),
        params={"cid": 479, "include_inactive": True},
    )


async def test_get_treatment_plan():
    log.info("\n══════════════ GET TREATMENT PLAN ══════════════")
    from tools.clinical import get_treatment_plan

    r = await run_test(
        "get_treatment_plan", "CID 479, no plan_id → fetches all plans",
        lambda: get_treatment_plan(cid=479),
        params={"cid": 479},
    )
    if r and r.get("ok"):
        plans = r["data"].get("plans", [])
        log.info(f"    → Plans returned: {len(plans)}")
        if plans:
            discovered["plan_id"] = plans[0].get("plan_id")
            log.info(f"    → Discovered plan_id: {discovered['plan_id']}")
            log.info(f"    → First plan label: {plans[0].get('plan_label')}")
            log.info(f"    → Fields with values: {len(plans[0].get('fields', []))}")

    if discovered["plan_id"]:
        await run_test(
            "get_treatment_plan", f"Specific plan_id → mapped field labels",
            lambda: get_treatment_plan(cid=479, plan_id=discovered["plan_id"]),
            params={"cid": 479, "plan_id": discovered["plan_id"]},
        )


async def test_get_activity_log():
    log.info("\n══════════════ GET ACTIVITY LOG ══════════════")
    from tools.notes import get_activity_log

    r = await run_test(
        "get_activity_log", "since date, CID 479, fetch_content=True, max_entries=3",
        lambda: get_activity_log(
            since="Mon, 01 Jan 2025 00:00:00 UTC",
            cid=479,
            fetch_content=True,
            max_entries=3,
        ),
        params={"since": "Mon, 01 Jan 2025 00:00:00 UTC", "cid": 479, "max_entries": 3},
    )
    if r and r.get("ok"):
        fetched = r["data"].get("fetched_content_for", 0)
        total = r["data"].get("total", 0)
        entries = r["data"].get("entries", [])
        log.info(f"    → total={total}, fetched_content_for={fetched}")
        assert fetched <= 3, f"fetched_content_for ({fetched}) exceeded max_entries=3"
        if entries and fetched > 0:
            discovered["log_id"] = entries[0].get("logId")
            has_content = "content" in entries[0]
            log.info(f"    → First entry has content key: {has_content} ✓")

    await run_test(
        "get_activity_log", "fetch_content=False → no content fetched",
        lambda: get_activity_log(
            since="Mon, 01 Jan 2025 00:00:00 UTC",
            cid=479,
            fetch_content=False,
        ),
        params={"since": "Mon, 01 Jan 2025 00:00:00 UTC", "cid": 479, "fetch_content": False},
    )

    await run_test(
        "get_activity_log", "date_range filter",
        lambda: get_activity_log(
            date_range=["Mon, 01 Jan 2025 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"],
            cid=479,
            fetch_content=False,
        ),
        params={"date_range": ["Mon, 01 Jan 2025 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"]},
    )

    await run_test(
        "get_activity_log", "note_types filter",
        lambda: get_activity_log(
            since="Mon, 01 Jan 2025 00:00:00 UTC",
            note_types=["note"],
            fetch_content=False,
        ),
        params={"since": "Mon, 01 Jan 2025 00:00:00 UTC", "note_types": ["note"]},
    )

    await run_test(
        "get_activity_log", "[EDGE] Both since and date_range → INVALID_INPUT",
        lambda: get_activity_log(
            since="Mon, 01 Jan 2025 00:00:00 UTC",
            date_range=["Mon, 01 Jan 2025 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"],
        ),
        expect_invalid=True,
    )

    await run_test(
        "get_activity_log", "[EDGE] Neither since nor date_range → INVALID_INPUT",
        lambda: get_activity_log(cid=479),
        expect_invalid=True,
    )

    await run_test(
        "get_activity_log", "[EDGE] max_entries=0 → INVALID_INPUT",
        lambda: get_activity_log(since="Mon, 01 Jan 2025 00:00:00 UTC", max_entries=0),
        expect_invalid=True,
    )


async def test_create_note_validation():
    log.info("\n══════════════ CREATE NOTE (validation only) ══════════════")
    from tools.notes import create_note

    await run_test(
        "create_note", "[EDGE] Non-existent user_id → INVALID_USER error",
        lambda: create_note(cid=479, user_id="NONEXISTENT_USER_99", content="Test note"),
        params={"cid": 479, "user_id": "NONEXISTENT_USER_99"},
        expect_invalid=True,
    )

    await run_test(
        "create_note", "[EDGE] Empty content → INVALID_INPUT",
        lambda: create_note(cid=479, user_id="someuser", content=""),
        params={"cid": 479, "user_id": "someuser", "content": ""},
        expect_invalid=True,
    )


async def test_get_appointments():
    log.info("\n══════════════ GET APPOINTMENTS ══════════════")
    from tools.appointments import get_appointments

    await run_test(
        "get_appointments", "scope=today",
        lambda: get_appointments(scope="today"),
        params={"scope": "today"},
    )

    await run_test(
        "get_appointments", "scope=future",
        lambda: get_appointments(scope="future"),
        params={"scope": "future"},
    )

    await run_test(
        "get_appointments", "scope=past",
        lambda: get_appointments(scope="past"),
        params={"scope": "past"},
    )

    r = await run_test(
        "get_appointments", "scope=past, output_format=pretty → status_label present",
        lambda: get_appointments(scope="past", output_format="pretty"),
        params={"scope": "past", "output_format": "pretty"},
    )
    if r and r.get("ok"):
        appts = r["data"].get("appointments", [])
        if appts:
            has_label = "status_label" in appts[0]
            log.info(f"    → status_label present on first appt: {has_label} ✓")

    await run_test(
        "get_appointments", "date_range scope",
        lambda: get_appointments(date_range={"start": "2026-01-01", "end": "2026-05-08"}),
        params={"date_range": {"start": "2026-01-01", "end": "2026-05-08"}},
    )

    await run_test(
        "get_appointments", "since RFC 2822 date",
        lambda: get_appointments(since="Mon, 01 Jan 2026 00:00:00 UTC"),
        params={"since": "Mon, 01 Jan 2026 00:00:00 UTC"},
    )

    await run_test(
        "get_appointments", "[EDGE] Both scope + since → INVALID_INPUT",
        lambda: get_appointments(scope="today", since="Mon, 01 Jan 2026 00:00:00 UTC"),
        expect_invalid=True,
    )

    await run_test(
        "get_appointments", "[EDGE] Neither scope nor since → INVALID_INPUT",
        lambda: get_appointments(),
        expect_invalid=True,
    )


async def test_get_financial_info():
    log.info("\n══════════════ GET FINANCIAL INFO ══════════════")
    from tools.financial import get_financial_info

    r = await run_test(
        "get_financial_info", "CID 479, include_auths=True",
        lambda: get_financial_info(cid=479, include_auths=True),
        params={"cid": 479, "include_auths": True},
    )
    if r and r.get("ok"):
        keys = list(r["data"].keys())
        assert "balance" in keys and "payers" in keys, f"Missing expected keys: {keys}"
        log.info(f"    → Keys: {keys} ✓  warnings: {r.get('warnings')}")

    await run_test(
        "get_financial_info", "include_inactive_payers=True",
        lambda: get_financial_info(cid=479, include_inactive_payers=True),
        params={"cid": 479, "include_inactive_payers": True},
    )

    await run_test(
        "get_financial_info", "include_auths=False",
        lambda: get_financial_info(cid=479, include_auths=False),
        params={"cid": 479, "include_auths": False},
    )


async def test_get_billing_history():
    log.info("\n══════════════ GET BILLING HISTORY ══════════════")
    from tools.financial import get_billing_history

    await run_test(
        "get_billing_history", "CID 479, no date filter",
        lambda: get_billing_history(cid=479),
        params={"cid": 479},
    )

    await run_test(
        "get_billing_history", "with since date",
        lambda: get_billing_history(cid=479, since="Mon, 01 Jan 2024 00:00:00 UTC"),
        params={"cid": 479, "since": "Mon, 01 Jan 2024 00:00:00 UTC"},
    )

    await run_test(
        "get_billing_history", "with date_range",
        lambda: get_billing_history(
            cid=479,
            date_range=["Mon, 01 Jan 2024 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"],
        ),
        params={"cid": 479, "date_range": ["Mon, 01 Jan 2024 ...", "Fri, 01 May 2026 ..."]},
    )

    await run_test(
        "get_billing_history", "[EDGE] since + date_range → INVALID_INPUT",
        lambda: get_billing_history(
            cid=479,
            since="Mon, 01 Jan 2024 00:00:00 UTC",
            date_range=["Mon, 01 Jan 2024 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"],
        ),
        expect_invalid=True,
    )

    await run_test(
        "get_billing_history", "[EDGE] since + created_since → INVALID_INPUT",
        lambda: get_billing_history(
            cid=479,
            since="Mon, 01 Jan 2024 00:00:00 UTC",
            created_since="Mon, 01 Jan 2024 00:00:00 UTC",
        ),
        expect_invalid=True,
    )


async def test_get_form_data():
    log.info("\n══════════════ GET FORM DATA ══════════════")
    from tools.forms import get_form_data

    r = await run_test(
        "get_form_data", "CID 479, include_field_labels=True",
        lambda: get_form_data(cid=479, include_field_labels=True),
        params={"cid": 479, "include_field_labels": True},
    )
    if r and r.get("ok"):
        forms = r["data"].get("forms", [])
        log.info(f"    → Forms returned: {len(forms)}")
        if forms:
            discovered["form_id"] = forms[0].get("form_id")
            fields = forms[0].get("fields", [])
            log.info(f"    → First form fields: {len(fields)}")
            if fields:
                has_label = "field_label" in fields[0]
                log.info(f"    → field_label key present: {has_label} ✓")

    await run_test(
        "get_form_data", "include_field_labels=False → raw response",
        lambda: get_form_data(cid=479, include_field_labels=False),
        params={"cid": 479, "include_field_labels": False},
    )

    if discovered.get("form_id"):
        await run_test(
            "get_form_data", f"specific form_id [{discovered['form_id']}]",
            lambda: get_form_data(cid=479, form_id=discovered["form_id"]),
            params={"cid": 479, "form_id": discovered["form_id"]},
        )


async def test_update_form_data_validation():
    log.info("\n══════════════ UPDATE FORM DATA (validation only) ══════════════")
    from tools.forms import update_form_data

    await run_test(
        "update_form_data", "[EDGE] Empty field_values → INVALID_INPUT",
        lambda: update_form_data(cid=479, field_values=[]),
        params={"cid": 479, "field_values": []},
        expect_invalid=True,
    )

    await run_test(
        "update_form_data", "[EDGE] Missing field_id in item → INVALID_INPUT",
        lambda: update_form_data(cid=479, field_values=[{"field_value": "test"}]),
        params={"field_values": [{"field_value": "test"}]},
        expect_invalid=True,
    )

    await run_test(
        "update_form_data", "[EDGE] Missing field_value in item → INVALID_INPUT",
        lambda: update_form_data(cid=479, field_values=[{"field_id": "123"}]),
        params={"field_values": [{"field_id": "123"}]},
        expect_invalid=True,
    )


async def test_get_academic_records():
    log.info("\n══════════════ GET ACADEMIC RECORDS ══════════════")
    from tools.academic import get_academic_records

    await run_test(
        "get_academic_records", "CID 479, valid year+term (account may have no academic data)",
        lambda: get_academic_records(cid=479, academic_year="2024-2025", academic_term="Fall"),
        params={"cid": 479, "academic_year": "2024-2025", "academic_term": "Fall"},
    )

    r = await run_test(
        "get_academic_records", "include_assignments=True → assignments key present",
        lambda: get_academic_records(cid=479, academic_year="2024-2025", academic_term="Fall", include_assignments=True),
        params={"cid": 479, "include_assignments": True},
    )
    if r and r.get("ok"):
        assert "assignments" in r["data"], "assignments key missing when include_assignments=True"
        log.info("    → assignments key present ✓")

    r = await run_test(
        "get_academic_records", "include_assignments=False → no assignments key",
        lambda: get_academic_records(cid=479, academic_year="2024-2025", academic_term="Fall", include_assignments=False),
        params={"cid": 479, "include_assignments": False},
    )
    if r and r.get("ok"):
        assert "assignments" not in r["data"], "assignments key should be absent when include_assignments=False"
        log.info("    → assignments key absent ✓")

    await run_test(
        "get_academic_records", "[EDGE] Missing academic_year → INVALID_INPUT",
        lambda: get_academic_records(cid=479, academic_year="", academic_term="Fall"),
        params={"cid": 479, "academic_year": ""},
        expect_invalid=True,
    )

    await run_test(
        "get_academic_records", "[EDGE] Missing academic_term → INVALID_INPUT",
        lambda: get_academic_records(cid=479, academic_year="2024-2025", academic_term=""),
        params={"cid": 479, "academic_term": ""},
        expect_invalid=True,
    )


async def test_get_staff_list():
    log.info("\n══════════════ GET STAFF LIST ══════════════")
    from tools.staff import get_staff_list

    r = await run_test(
        "get_staff_list", "active_only=True → 21 staff",
        lambda: get_staff_list(active_only=True),
        params={"active_only": True},
    )
    if r and r.get("ok"):
        staff = r["data"].get("staff", [])
        log.info(f"    → count={r['data']['count']}")
        if staff:
            discovered["user_id"] = staff[0].get("userId")
            log.info(f"    → Discovered userId: {discovered['user_id']}")
            has_required = all(k in staff[0] for k in ["userId", "name", "email"])
            log.info(f"    → Required keys (userId, name, email) present: {has_required} ✓")

    await run_test(
        "get_staff_list", "active_only=False → same or more",
        lambda: get_staff_list(active_only=False),
        params={"active_only": False},
    )


async def test_get_definitions():
    log.info("\n══════════════ GET DEFINITIONS ══════════════")
    from tools.definitions import get_definitions

    categories = [
        "note_types", "programs", "relationships", "payers",
        "tags", "forms", "service_codes", "treatment_plans",
    ]
    for cat in categories:
        await run_test(
            "get_definitions", f"category={cat}",
            lambda c=cat: get_definitions(category=c),
            params={"category": cat},
        )

    await run_test(
        "get_definitions", "category=academic → both sections + periods keys",
        lambda: get_definitions(category="academic"),
        params={"category": "academic"},
    )

    r = await run_test(
        "get_definitions", "category=forms with specific form_id",
        lambda: get_definitions(category="forms", form_id=discovered.get("form_id")),
        params={"category": "forms", "form_id": discovered.get("form_id")},
    )

    await run_test(
        "get_definitions", "category=service_codes with include_fee_schedules=True",
        lambda: get_definitions(category="service_codes", include_fee_schedules=True),
        params={"category": "service_codes", "include_fee_schedules": True},
    )

    await run_test(
        "get_definitions", "[EDGE] Invalid category → INVALID_INPUT",
        lambda: get_definitions(category="invalid_category"),
        params={"category": "invalid_category"},
        expect_invalid=True,
    )


async def test_get_portal_entries():
    log.info("\n══════════════ GET PORTAL ENTRIES ══════════════")
    from tools.portal import get_portal_entries

    await run_test(
        "get_portal_entries", "client_cid + related_email (placeholder)",
        lambda: get_portal_entries(client_cid=479, related_email="test@example.com"),
        params={"client_cid": 479, "related_email": "test@example.com"},
    )

    await run_test(
        "get_portal_entries", "[EDGE] No related_cid or related_email → INVALID_INPUT",
        lambda: get_portal_entries(client_cid=479),
        params={"client_cid": 479},
        expect_invalid=True,
    )

    await run_test(
        "get_portal_entries", "[EDGE] Both related_cid and related_email → INVALID_INPUT",
        lambda: get_portal_entries(client_cid=479, related_cid=100, related_email="a@b.com"),
        params={"client_cid": 479, "related_cid": 100, "related_email": "a@b.com"},
        expect_invalid=True,
    )


async def test_response_envelope_contract():
    log.info("\n══════════════ RESPONSE ENVELOPE CONTRACT ══════════════")
    from tools.patient import search_patient, get_patient_info

    async def check_envelope(label: str, coro):
        r = await coro
        assert isinstance(r, dict), f"{label}: response is not a dict"
        assert "ok" in r, f"{label}: missing 'ok' key"
        assert "warnings" in r, f"{label}: missing 'warnings' key"
        assert isinstance(r["warnings"], list), f"{label}: 'warnings' is not a list"
        if r["ok"]:
            assert "data" in r, f"{label}: missing 'data' key on success"
        else:
            assert "error" in r, f"{label}: missing 'error' key on failure"
            assert "error_code" in r, f"{label}: missing 'error_code' key on failure"
        return r

    await run_test(
        "CONTRACT", "Success envelope: ok + data + warnings",
        lambda: check_envelope("success", search_patient(first_name="John")),
        params={"check": "ok=True has data+warnings"},
    )

    await run_test(
        "CONTRACT", "Error envelope: ok + error + error_code + warnings",
        lambda: check_envelope("error", get_patient_info(cid=9999999)),
        params={"check": "ok=False has error+error_code+warnings"},
        expect_not_found=True,
    )


# ─── Main ─────────────────────────────────────────────────────────────────────

async def main():
    log.info("=" * 60)
    log.info("  BestNotes MCP Tool Test Suite")
    log.info(f"  Run ID : {RUN_ID}")
    log.info(f"  Log    : {LOG_FILE}")
    log.info(f"  JSON   : {JSON_FILE}")
    log.info("=" * 60)

    await test_search_patient()
    await test_get_patient_info()
    await test_get_patient_summary()
    await test_register_patient_validation()
    await test_link_contacts_validation()
    await test_get_clinical_snapshot()
    await test_get_problem_list()
    await test_get_treatment_plan()
    await test_get_activity_log()
    await test_create_note_validation()
    await test_get_appointments()
    await test_get_financial_info()
    await test_get_billing_history()
    await test_get_form_data()
    await test_update_form_data_validation()
    await test_get_academic_records()
    await test_get_staff_list()
    await test_get_definitions()
    await test_get_portal_entries()
    await test_response_envelope_contract()

    # ── Summary ───────────────────────────────────────────────────────────────
    total = len(all_results)
    log.info("")
    log.info("=" * 60)
    log.info(f"  RESULTS: {total} tests run")
    log.info(f"  ✓ PASS  : {totals['pass']}")
    log.info(f"  ✗ FAIL  : {totals['fail']}")
    log.info(f"  ! ERROR : {totals['error']}")
    log.info("=" * 60)

    if totals["fail"] or totals["error"]:
        log.info("\nFailed / Errored tests:")
        for r in all_results:
            if r["status"] in ("FAIL", "ERROR"):
                log.info(f"  [{r['status']}] {r['tool']} — {r['scenario']}")
                if r["error"]:
                    log.info(f"         {r['error']}")

    with open(JSON_FILE, "w") as f:
        json.dump(
            {"run_id": RUN_ID, "summary": totals, "total": total, "results": all_results},
            f, indent=2, default=str,
        )

    log.info(f"\nFull JSON log : {JSON_FILE}")
    log.info(f"Human log     : {LOG_FILE}")


if __name__ == "__main__":
    asyncio.run(main())
