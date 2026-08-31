#!/usr/bin/env python3
"""
BestNotes Endpoint Test Suite
Tests all endpoint wrappers with real API calls + validation edge cases.
Logs are saved to tests/logs/ — NOTE: logs may contain PHI, store securely.

Usage:
    cd /home/dev/bestnotes_mcp
    venv/bin/python tests/test_endpoints.py
"""

import sys
import json
import time
import logging
from datetime import datetime
from pathlib import Path

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

# ─── Logging Setup ────────────────────────────────────────────────────────────

LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

RUN_ID = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
LOG_FILE  = LOG_DIR / f"test_run_{RUN_ID}.log"
JSON_FILE = LOG_DIR / f"test_run_{RUN_ID}.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)

# ─── Test Runner ─────────────────────────────────────────────────────────────

all_results: list[dict] = []
totals = {"pass": 0, "fail": 0, "error": 0}


def run_test(endpoint: str, scenario: str, fn, params: dict | None = None, expect_error: bool = False):
    """
    Execute one test case. Logs endpoint, scenario, input params, response summary.
    expect_error=True means we expect a ValueError/TypeError (validation guard).
    Returns the raw response so later tests can chain off discovered data.
    """
    log.info("")
    log.info(f"┌─ {endpoint}")
    log.info(f"│  Scenario : {scenario}")
    if params:
        log.info(f"│  Input    : {json.dumps(params, default=str)}")

    start = time.time()
    status = "PASS"
    response = None
    error_msg = None

    try:
        response = fn()

        if expect_error:
            status = "FAIL"
            error_msg = "Expected a ValueError but none was raised"
            log.error(f"│  [FAIL]  Expected error not raised")
        else:
            status = "PASS"
            summary = _summarise(response)
            log.info(f"│  [PASS]  {summary}")

    except (ValueError, TypeError) as e:
        if expect_error:
            status = "PASS"
            error_msg = str(e)
            log.info(f"│  [PASS]  Correctly raised {type(e).__name__}: {e}")
        else:
            status = "FAIL"
            error_msg = str(e)
            log.error(f"│  [FAIL]  Unexpected {type(e).__name__}: {e}")

    except Exception as e:
        status = "ERROR"
        error_msg = str(e)
        log.error(f"│  [ERROR] {type(e).__name__}: {e}")

    duration = round(time.time() - start, 3)
    log.info(f"└─ {status}  ({duration}s)")

    totals[status.lower() if status != "PASS" else "pass"] += 1 if status == "PASS" else 0
    if status == "FAIL":  totals["fail"]  += 1
    if status == "ERROR": totals["error"] += 1
    if status == "PASS":  totals["pass"]  += 1

    all_results.append({
        "endpoint":    endpoint,
        "scenario":    scenario,
        "status":      status,
        "duration_sec": duration,
        "input":       params,
        "error":       error_msg,
        "response":    response,
    })

    return response


def _summarise(response) -> str:
    """Return a one-line summary of a response for the log."""
    if response is None:
        return "No response"
    if isinstance(response, list):
        return f"List with {len(response)} item(s)"
    if isinstance(response, dict):
        data = response.get("data", response)
        parts = []
        if isinstance(data, dict):
            for key in ["total", "action", "message"]:
                if key in data:
                    parts.append(f"{key}={data[key]}")
            # Count items in first list value found
            for k, v in data.items():
                if isinstance(v, list):
                    parts.append(f"{k}[]={len(v)}")
                    break
        return "  |  ".join(parts) if parts else f"Keys: {list(response.keys())}"
    return str(response)[:120]


# ─── Shared State: data discovered during tests used by later tests ───────────

discovered: dict = {
    "cid":      None,   # first real patient CID found
    "log_id":   None,   # first real logId found
    "plan_id":  None,   # first asmt/tx plan ID found
    "ayear":    None,   # academic year
    "aterm":    None,   # academic term
}


# ─── Test Groups ─────────────────────────────────────────────────────────────

def test_auth():
    log.info("\n══════════════ AUTH ══════════════")
    from auth.hmac_auth import generate_auth_headers

    def check():
        h = generate_auth_headers()
        assert "apiKey"       in h, "Missing apiKey"
        assert "apiDate"      in h, "Missing apiDate"
        assert "apiSignature" in h, "Missing apiSignature"
        assert len(h["apiSignature"]) == 64, f"Bad sig length {len(h['apiSignature'])}"
        return h

    run_test("AUTH", "HMAC headers generated correctly",
             check, params={"check": "keys + signature length"})


def test_contact():
    log.info("\n══════════════ GET CONTACT ══════════════")
    from endpoints.contact import get_contact

    # Happy: modified date (discovers real CIDs)
    result = run_test(
        "GET CONTACT", "All contacts modified since 2024",
        lambda: get_contact(modified="Mon, 01 Jan 2024 00:00:00 UTC"),
        params={"modified": "Mon, 01 Jan 2024 00:00:00 UTC"},
    )

    # Try to extract a CID for downstream tests
    if isinstance(result, list) and result:
        discovered["cid"] = result[0].get("cid")
        log.info(f"    → Discovered CID: {discovered['cid']}")
    elif isinstance(result, dict):
        contacts = result.get("data", {}).get("contacts", [])
        if contacts:
            discovered["cid"] = contacts[0].get("cid")
            log.info(f"    → Discovered CID: {discovered['cid']}")

    # Happy: search by first name
    run_test(
        "GET CONTACT", "Search by first name",
        lambda: get_contact(first_name="John"),
        params={"firstName": "John"},
    )

    # Happy: by CID list with optional flags
    if discovered["cid"]:
        cid = int(discovered["cid"])
        run_test(
            "GET CONTACT", "By CID with levelOfCare + related + SMS",
            lambda: get_contact(
                cid_list=[cid],
                get_level_of_care=True,
                get_related=True,
                get_sms_opt_in_status=True,
            ),
            params={"cidList": [cid], "getLevelOfCare": True, "getRelated": True, "getSmsOptInStatus": True},
        )

    # Edge: no params
    run_test(
        "GET CONTACT", "[EDGE] No filter params → ValueError",
        lambda: get_contact(),
        expect_error=True,
    )


def test_diagnosis():
    log.info("\n══════════════ GET DIAGNOSIS ══════════════")
    from endpoints.diagnosis import get_diagnosis

    if discovered["cid"]:
        cid = int(discovered["cid"])
        run_test(
            "GET DIAGNOSIS", f"Valid cidList [{cid}]",
            lambda: get_diagnosis(cid_list=[cid]),
            params={"cidList": [cid]},
        )

    # Edge: empty list
    run_test(
        "GET DIAGNOSIS", "[EDGE] Empty cidList → ValueError",
        lambda: get_diagnosis(cid_list=[]),
        expect_error=True,
    )


def test_medications():
    log.info("\n══════════════ GET MEDICATIONS ══════════════")
    from endpoints.medications import get_medications

    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET MEDICATIONS", f"All meds for CID [{cid}]",
            lambda: get_medications(cid=cid),
            params={"cid": cid},
        )
        run_test(
            "GET MEDICATIONS", f"CID [{cid}] filtered by modified date",
            lambda: get_medications(cid=cid, modified="Fri, 01 Jan 2021 00:00:00 UTC"),
            params={"cid": cid, "modified": "Fri, 01 Jan 2021 00:00:00 UTC"},
        )
    else:
        log.warning("    → Skipped: no CID discovered")


def test_allergies():
    log.info("\n══════════════ GET ALLERGIES ══════════════")
    from endpoints.allergies import get_allergies

    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET ALLERGIES", f"All allergies for CID [{cid}]",
            lambda: get_allergies(cid=cid),
            params={"cid": cid},
        )
        run_test(
            "GET ALLERGIES", f"CID [{cid}] filtered by modified date",
            lambda: get_allergies(cid=cid, modified="Fri, 01 Jan 2021 00:00:00 UTC"),
            params={"cid": cid, "modified": "Fri, 01 Jan 2021 00:00:00 UTC"},
        )
    else:
        log.warning("    → Skipped: no CID discovered")


def test_vitals():
    log.info("\n══════════════ GET VITALS ══════════════")
    from endpoints.vitals import get_vitals

    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET VITALS", f"Vitals for CID [{cid}]",
            lambda: get_vitals(cid=cid),
            params={"cid": cid},
        )
    else:
        log.warning("    → Skipped: no CID discovered")


def test_log_feed():
    log.info("\n══════════════ GET LOG FEED ══════════════")
    from endpoints.log_feed import get_log_feed

    # Happy: modified date, discovers logId for log_entry test
    result = run_test(
        "GET LOG FEED", "All notes since 2025",
        lambda: get_log_feed(modified="Wed, 01 Jan 2025 00:00:00 UTC"),
        params={"modified": "Wed, 01 Jan 2025 00:00:00 UTC"},
    )
    entries = result.get("data", {}).get("logEntries", []) if isinstance(result, dict) else []
    if entries:
        discovered["log_id"] = entries[0].get("logId")
        log.info(f"    → Discovered logId: {discovered['log_id']}")

    # Happy: note type filter
    run_test(
        "GET LOG FEED", "Filter by noteType='note'",
        lambda: get_log_feed(
            modified="Wed, 01 Jan 2025 00:00:00 UTC",
            note_types=["note"],
        ),
        params={"modified": "Wed, 01 Jan 2025 00:00:00 UTC", "noteTypes": ["note"]},
    )

    # Happy: modifiedBetween
    run_test(
        "GET LOG FEED", "modifiedBetween date range",
        lambda: get_log_feed(modified_between=[
            "Wed, 01 Jan 2025 00:00:00 UTC",
            "Fri, 01 May 2026 00:00:00 UTC",
        ]),
        params={"modifiedBetween": ["Wed, 01 Jan 2025 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"]},
    )

    # Happy: filter by CID
    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET LOG FEED", f"Filter by CID [{cid}]",
            lambda: get_log_feed(
                modified="Wed, 01 Jan 2025 00:00:00 UTC",
                cid=cid,
            ),
            params={"modified": "Wed, 01 Jan 2025 00:00:00 UTC", "cid": cid},
        )

    # Edge: no date params
    run_test(
        "GET LOG FEED", "[EDGE] No date param → ValueError",
        lambda: get_log_feed(),
        expect_error=True,
    )

    # Edge: both modified and modifiedBetween
    run_test(
        "GET LOG FEED", "[EDGE] Both modified + modifiedBetween → ValueError",
        lambda: get_log_feed(
            modified="Wed, 01 Jan 2025 00:00:00 UTC",
            modified_between=["Wed, 01 Jan 2025 00:00:00 UTC", "Fri, 01 May 2026 00:00:00 UTC"],
        ),
        expect_error=True,
    )


def test_log_entry():
    log.info("\n══════════════ GET LOG ENTRY ══════════════")
    from endpoints.log_entry import get_log_entry

    if discovered["log_id"]:
        lid = discovered["log_id"]
        run_test(
            "GET LOG ENTRY", f"Full content of logId [{lid}]",
            lambda: get_log_entry(log_id=lid),
            params={"logId": lid},
        )
    else:
        log.warning("    → Skipped: no logId discovered from log_feed")


def test_appointments():
    log.info("\n══════════════ GET APPOINTMENTS ══════════════")
    from endpoints.appointments import get_appointments

    run_test(
        "GET APPOINTMENTS", "scope=today",
        lambda: get_appointments(scope="today"),
        params={"scope": "today"},
    )
    run_test(
        "GET APPOINTMENTS", "scope=future, output=pretty",
        lambda: get_appointments(scope="future", output="pretty"),
        params={"scope": "future", "output": "pretty"},
    )
    run_test(
        "GET APPOINTMENTS", "scope=past",
        lambda: get_appointments(scope="past"),
        params={"scope": "past"},
    )
    run_test(
        "GET APPOINTMENTS", "Date range scope Jan–May 2026",
        lambda: get_appointments(scope={"start": "2026-01-01", "end": "2026-05-08"}),
        params={"scope": {"start": "2026-01-01", "end": "2026-05-08"}},
    )
    run_test(
        "GET APPOINTMENTS", "modified param (RFC-2822 with timezone)",
        lambda: get_appointments(modified="Mon, 01 Jan 2026 00:00:00 UTC"),
        params={"modified": "Mon, 01 Jan 2026 00:00:00 UTC"},
    )

    # Edge: no scope or modified
    run_test(
        "GET APPOINTMENTS", "[EDGE] No scope or modified → ValueError",
        lambda: get_appointments(),
        expect_error=True,
    )
    # Edge: both scope and modified
    run_test(
        "GET APPOINTMENTS", "[EDGE] Both scope + modified → ValueError",
        lambda: get_appointments(scope="future", modified="Mon, 01 Jan 2026 00:00:00"),
        expect_error=True,
    )


def test_ledger():
    log.info("\n══════════════ GET LEDGER BALANCE ══════════════")
    from endpoints.ledger import get_ledger_balance

    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET LEDGER BALANCE", f"Balance for CID [{cid}]",
            lambda: get_ledger_balance(cid=cid),
            params={"cid": cid},
        )
    else:
        log.warning("    → Skipped: no CID discovered")


def test_payers():
    log.info("\n══════════════ GET PAYERS ══════════════")
    from endpoints.payers import get_payers

    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET PAYERS", f"Payers for CID [{cid}]",
            lambda: get_payers(cid=cid),
            params={"cid": cid},
        )
        run_test(
            "GET PAYERS", f"CID [{cid}] with auths + inactive",
            lambda: get_payers(cid=cid, include_auths=True, include_inactive=True),
            params={"cid": cid, "includeAuths": True, "includeInactive": True},
        )

    # Edge: no CID
    run_test(
        "GET PAYERS", "[EDGE] No CID → ValueError",
        lambda: get_payers(),
        expect_error=True,
    )


def test_problem_list():
    log.info("\n══════════════ GET PROBLEM LIST ══════════════")
    from endpoints.problem_list import get_problem_list

    if discovered["cid"]:
        cid = discovered["cid"]
        run_test(
            "GET PROBLEM LIST", f"Basic list for CID [{cid}]",
            lambda: get_problem_list(cid=cid),
            params={"cid": cid},
        )
        run_test(
            "GET PROBLEM LIST", f"CID [{cid}] with details + inactive",
            lambda: get_problem_list(cid=cid, include_details=True, include_inactive=True),
            params={"cid": cid, "includeDetails": True, "includeInactive": True},
        )
    else:
        log.warning("    → Skipped: no CID discovered")


def test_users():
    log.info("\n══════════════ GET USERS ══════════════")
    from endpoints.users import get_users

    run_test(
        "GET USERS", "All users",
        lambda: get_users(),
        params={},
    )
    run_test(
        "GET USERS", "Active users only",
        lambda: get_users(active=True),
        params={"active": True},
    )


def test_put_documentation_validation():
    log.info("\n══════════════ PUT DOCUMENTATION (validation only) ══════════════")
    from endpoints.put_documentation import put_documentation

    run_test(
        "PUT DOCUMENTATION", "[EDGE] No CID → ValueError",
        lambda: put_documentation(user_id="testuser"),
        params={"userId": "testuser"},
        expect_error=True,
    )
    run_test(
        "PUT DOCUMENTATION", "[EDGE] No documentType or documentGroupId → ValueError",
        lambda: put_documentation(user_id="testuser", cid=2113),
        params={"userId": "testuser", "cid": 2113},
        expect_error=True,
    )


def test_log_type_definition():
    log.info("\n══════════════ GET LOG TYPE DEFINITION ══════════════")
    from endpoints.log_type_definition import get_log_type_definition

    run_test(
        "GET LOG TYPE DEFINITION", "All log types for account",
        lambda: get_log_type_definition(),
        params={},
    )


def test_data_form_definition():
    log.info("\n══════════════ GET DATA FORM DEFINITION ══════════════")
    from endpoints.data_form_definition import get_data_form_definition

    result = run_test(
        "GET DATA FORM DEFINITION", "All form definitions",
        lambda: get_data_form_definition(),
        params={},
    )
    # Try to discover a formId for downstream test
    forms = []
    if isinstance(result, dict):
        forms = result.get("data", {}).get("forms", []) if isinstance(result.get("data"), dict) else []
        if not forms and isinstance(result.get("data"), list):
            forms = result["data"]
    if forms and isinstance(forms[0], dict):
        form_id = forms[0].get("formId") or forms[0].get("id")
        if form_id:
            discovered["form_id"] = form_id
            log.info(f"    → Discovered formId: {form_id}")
            run_test(
                "GET DATA FORM DEFINITION", f"Single form [{form_id}]",
                lambda: get_data_form_definition(form_id=form_id),
                params={"formId": form_id},
            )


def test_data_form():
    log.info("\n══════════════ GET DATA FORM ══════════════")
    from endpoints.data_form import get_data_form

    if discovered.get("cid"):
        cid = discovered["cid"]
        run_test(
            "GET DATA FORM", f"Data form for CID [{cid}]",
            lambda: get_data_form(cid_list=[cid]),
            params={"cidList": [cid]},
        )
    run_test(
        "GET DATA FORM", "By modified date 2024",
        lambda: get_data_form(modified="Mon, 01 Jan 2024 00:00:00 UTC"),
        params={"modified": "Mon, 01 Jan 2024 00:00:00 UTC"},
    )
    # Edge: no cid_list or modified
    run_test(
        "GET DATA FORM", "[EDGE] No cid_list or modified → ValueError",
        lambda: get_data_form(),
        expect_error=True,
    )


def test_asmt_tx_plan_definition():
    log.info("\n══════════════ GET ASMT TX PLAN DEFINITION ══════════════")
    from endpoints.asmt_tx_plan_definition import get_asmt_tx_plan_definition

    result = run_test(
        "GET ASMT TX PLAN DEFINITION", "All plan definitions",
        lambda: get_asmt_tx_plan_definition(),
        params={},
    )
    # Discover a plan_id
    if isinstance(result, dict):
        plans = result.get("data", [])
        if isinstance(plans, list) and plans:
            plan_id = plans[0].get("planid") or plans[0].get("planId")
            if plan_id:
                discovered["plan_id"] = plan_id
                log.info(f"    → Discovered planId: {plan_id}")
        elif isinstance(result.get("data"), dict):
            plans = list(result["data"].values())
            if plans and isinstance(plans[0], dict):
                plan_id = plans[0].get("planid") or plans[0].get("planId")
                if plan_id:
                    discovered["plan_id"] = plan_id
                    log.info(f"    → Discovered planId: {plan_id}")


def test_asmt_tx_plan():
    log.info("\n══════════════ GET ASMT TX PLAN ══════════════")
    from endpoints.asmt_tx_plan import get_asmt_tx_plan

    if discovered.get("cid") and discovered.get("plan_id"):
        cid = discovered["cid"]
        plan_id = discovered["plan_id"]
        run_test(
            "GET ASMT TX PLAN", f"Plan [{plan_id}] for CID [{cid}]",
            lambda: get_asmt_tx_plan(cid_list=[cid], plan_id=plan_id),
            params={"cidList": [cid], "planId": plan_id},
        )
    else:
        log.warning("    → Skipped: no CID or planId discovered")

    # Edge cases
    run_test(
        "GET ASMT TX PLAN", "[EDGE] Empty cidList → ValueError",
        lambda: get_asmt_tx_plan(cid_list=[], plan_id="IA"),
        expect_error=True,
    )
    run_test(
        "GET ASMT TX PLAN", "[EDGE] No plan_id → ValueError",
        lambda: get_asmt_tx_plan(cid_list=[123], plan_id=""),
        expect_error=True,
    )


def test_payer_definition():
    log.info("\n══════════════ GET PAYER DEFINITION ══════════════")
    from endpoints.payer_definition import get_payer_definition

    run_test(
        "GET PAYER DEFINITION", "All payer definitions",
        lambda: get_payer_definition(),
        params={},
    )


def test_service_definitions():
    log.info("\n══════════════ GET SERVICE DEFINITIONS ══════════════")
    from endpoints.service_definitions import get_service_definitions

    run_test(
        "GET SERVICE DEFINITIONS", "All service codes",
        lambda: get_service_definitions(),
        params={},
    )
    run_test(
        "GET SERVICE DEFINITIONS", "With fee schedules",
        lambda: get_service_definitions(include_fee_schedules=True),
        params={"includeFeeSchedules": True},
    )


def test_service_details():
    log.info("\n══════════════ GET SERVICE DETAILS ══════════════")
    from endpoints.service_details import get_service_details

    if discovered.get("cid"):
        cid = discovered["cid"]
        run_test(
            "GET SERVICE DETAILS", f"All service transactions for CID [{cid}]",
            lambda: get_service_details(cid=cid),
            params={"cid": cid},
        )
        run_test(
            "GET SERVICE DETAILS", f"CID [{cid}] filtered by modified date",
            lambda: get_service_details(cid=cid, modified="Mon, 01 Jan 2024 00:00:00 UTC"),
            params={"cid": cid, "modified": "Mon, 01 Jan 2024 00:00:00 UTC"},
        )
    else:
        log.warning("    → Skipped: no CID discovered")

    # Edge: multiple date filters
    run_test(
        "GET SERVICE DETAILS", "[EDGE] Multiple date filters → ValueError",
        lambda: get_service_details(
            cid=1,
            created="Mon, 01 Jan 2024 00:00:00 UTC",
            modified="Mon, 01 Jan 2024 00:00:00 UTC",
        ),
        expect_error=True,
    )


def test_tag_definition():
    log.info("\n══════════════ GET TAG DEFINITION ══════════════")
    from endpoints.tag_definition import get_tag_definition

    run_test(
        "GET TAG DEFINITION", "All tags for account",
        lambda: get_tag_definition(),
        params={},
    )


def test_program_definition():
    log.info("\n══════════════ GET PROGRAM DEFINITION ══════════════")
    from endpoints.program_definition import get_program_definition

    run_test(
        "GET PROGRAM DEFINITION", "All programs/levels of care",
        lambda: get_program_definition(),
        params={},
    )


def test_relationship_definition():
    log.info("\n══════════════ GET RELATIONSHIP DEFINITION ══════════════")
    from endpoints.relationship_definition import get_relationship_definition

    run_test(
        "GET RELATIONSHIP DEFINITION", "All relationship type codes",
        lambda: get_relationship_definition(),
        params={},
    )


def test_academic_definition():
    log.info("\n══════════════ GET ACADEMIC DEFINITION ══════════════")
    from endpoints.academic_definition import get_academic_definition

    result = run_test(
        "GET ACADEMIC DEFINITION", "All academic class sections",
        lambda: get_academic_definition(),
        params={},
    )
    # Discover ayear and aterm for downstream tests
    sections = []
    if isinstance(result, dict):
        sections = result.get("data", []) if isinstance(result.get("data"), list) else []
    if sections and isinstance(sections[0], dict):
        discovered["ayear"] = sections[0].get("ayear")
        discovered["aterm"] = sections[0].get("aterm")
        log.info(f"    → Discovered ayear={discovered['ayear']} aterm={discovered['aterm']}")


def test_academic_periods():
    log.info("\n══════════════ GET ACADEMIC PERIODS ══════════════")
    from endpoints.academic_periods import get_academic_period_definition

    run_test(
        "GET ACADEMIC PERIODS", "All period schedules",
        lambda: get_academic_period_definition(),
        params={},
    )


def test_academic_enrollment():
    log.info("\n══════════════ GET ACADEMIC ENROLLMENT ══════════════")
    from endpoints.academic_enrollment import get_academic_enrollment

    if discovered.get("cid") and discovered.get("ayear") and discovered.get("aterm"):
        cid = discovered["cid"]
        ayear = discovered["ayear"]
        aterm = discovered["aterm"]
        run_test(
            "GET ACADEMIC ENROLLMENT", f"CID [{cid}] ayear={ayear} aterm={aterm}",
            lambda: get_academic_enrollment(cid_list=[cid], ayear=ayear, aterm=aterm),
            params={"cidList": [cid], "ayear": ayear, "aterm": aterm},
        )
    else:
        log.warning("    → Skipped: no CID/ayear/aterm discovered (academic data may not exist)")

    # Edge cases
    run_test(
        "GET ACADEMIC ENROLLMENT", "[EDGE] Empty cidList → ValueError",
        lambda: get_academic_enrollment(cid_list=[], ayear="2024-2025", aterm="Fall"),
        expect_error=True,
    )
    run_test(
        "GET ACADEMIC ENROLLMENT", "[EDGE] No ayear → ValueError",
        lambda: get_academic_enrollment(cid_list=[123], ayear="", aterm="Fall"),
        expect_error=True,
    )
    run_test(
        "GET ACADEMIC ENROLLMENT", "[EDGE] No aterm → ValueError",
        lambda: get_academic_enrollment(cid_list=[123], ayear="2024-2025", aterm=""),
        expect_error=True,
    )


def test_academic_assignments():
    log.info("\n══════════════ GET ACADEMIC ASSIGNMENTS ══════════════")
    from endpoints.academic_assignments import get_academic_assignments

    if discovered.get("cid") and discovered.get("ayear"):
        cid = discovered["cid"]
        ayear = discovered["ayear"]
        run_test(
            "GET ACADEMIC ASSIGNMENTS", f"CID [{cid}] ayear={ayear}",
            lambda: get_academic_assignments(cid_list=[cid], ayear=ayear),
            params={"cidList": [cid], "ayear": ayear},
        )
        if discovered.get("aterm"):
            aterm = discovered["aterm"]
            run_test(
                "GET ACADEMIC ASSIGNMENTS", f"CID [{cid}] ayear={ayear} aterm={aterm}",
                lambda: get_academic_assignments(cid_list=[cid], ayear=ayear, aterm=aterm),
                params={"cidList": [cid], "ayear": ayear, "aterm": aterm},
            )
    else:
        log.warning("    → Skipped: no CID/ayear discovered (academic data may not exist)")

    # Edge cases
    run_test(
        "GET ACADEMIC ASSIGNMENTS", "[EDGE] Empty cidList → ValueError",
        lambda: get_academic_assignments(cid_list=[], ayear="2024-2025"),
        expect_error=True,
    )
    run_test(
        "GET ACADEMIC ASSIGNMENTS", "[EDGE] No ayear → ValueError",
        lambda: get_academic_assignments(cid_list=[123], ayear=""),
        expect_error=True,
    )


def test_portal_entries():
    log.info("\n══════════════ GET PORTAL ENTRIES ══════════════")
    from endpoints.portal_entries import get_portal_entries

    # We don't know valid relatedCID pairs, so validation tests only
    run_test(
        "GET PORTAL ENTRIES", "[EDGE] No clientCID or clientALTID → ValueError",
        lambda: get_portal_entries(related_cid=999),
        expect_error=True,
    )
    run_test(
        "GET PORTAL ENTRIES", "[EDGE] No relatedCID/ALTID/EMAIL → ValueError",
        lambda: get_portal_entries(client_cid=123),
        expect_error=True,
    )
    run_test(
        "GET PORTAL ENTRIES", "[EDGE] Both clientCID and clientALTID → ValueError",
        lambda: get_portal_entries(client_cid=123, client_alt_id="ALT001", related_cid=456),
        expect_error=True,
    )
    run_test(
        "GET PORTAL ENTRIES", "[EDGE] Two related identifiers → ValueError",
        lambda: get_portal_entries(client_cid=123, related_cid=456, related_email="a@b.com"),
        expect_error=True,
    )
    # Real call with discovered CID (may return empty if no portal configured)
    if discovered.get("cid"):
        cid = int(discovered["cid"])
        run_test(
            "GET PORTAL ENTRIES", f"CID [{cid}] with email placeholder",
            lambda: get_portal_entries(client_cid=cid, related_email="test@example.com"),
            params={"clientCID": cid, "relatedEMAIL": "test@example.com"},
        )


def test_put_contact_validation():
    log.info("\n══════════════ PUT CONTACT (validation only) ══════════════")
    from endpoints.put_contact import put_contact

    run_test(
        "PUT CONTACT", "[EDGE] Invalid type → ValueError",
        lambda: put_contact(contact_type="unknown", initial_contact="2025-01-01"),
        expect_error=True,
    )
    run_test(
        "PUT CONTACT", "[EDGE] Business without company → ValueError",
        lambda: put_contact(contact_type="business", initial_contact="2025-01-01"),
        expect_error=True,
    )
    run_test(
        "PUT CONTACT", "[EDGE] Client without first_name → ValueError",
        lambda: put_contact(contact_type="client", initial_contact="2025-01-01", last_name="Smith"),
        expect_error=True,
    )
    run_test(
        "PUT CONTACT", "[EDGE] Client without last_name → ValueError",
        lambda: put_contact(contact_type="client", initial_contact="2025-01-01", first_name="Jane"),
        expect_error=True,
    )


def test_put_contact_relationship_validation():
    log.info("\n══════════════ PUT CONTACT RELATIONSHIP (validation only) ══════════════")
    from endpoints.put_contact_relationship import put_contact_relationship

    run_test(
        "PUT CONTACT RELATIONSHIP", "[EDGE] Invalid relationship_type → ValueError",
        lambda: put_contact_relationship(
            primary_cid=1, related_cid=2, relationship_type="invalid"
        ),
        expect_error=True,
    )
    run_test(
        "PUT CONTACT RELATIONSHIP", "[EDGE] Code=OTH without other_name → ValueError",
        lambda: put_contact_relationship(
            primary_cid=1, related_cid=2, relationship_code="OTH"
        ),
        expect_error=True,
    )


def test_put_contact_datafield_validation():
    log.info("\n══════════════ PUT CONTACT DATAFIELD (validation only) ══════════════")
    from endpoints.put_contact_datafield import put_contact_datafield

    run_test(
        "PUT CONTACT DATAFIELD", "[EDGE] Empty contact_data → ValueError",
        lambda: put_contact_datafield(contact_data=[]),
        expect_error=True,
    )
    run_test(
        "PUT CONTACT DATAFIELD", "[EDGE] Entry missing cid → ValueError",
        lambda: put_contact_datafield(contact_data=[{"fieldValues": [{"fieldId": "1", "fieldValue": "x"}]}]),
        expect_error=True,
    )
    run_test(
        "PUT CONTACT DATAFIELD", "[EDGE] Entry missing fieldValues → ValueError",
        lambda: put_contact_datafield(contact_data=[{"cid": "123"}]),
        expect_error=True,
    )


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    log.info("=" * 60)
    log.info(f"  BestNotes Endpoint Test Suite")
    log.info(f"  Run ID : {RUN_ID}")
    log.info(f"  Log    : {LOG_FILE}")
    log.info(f"  JSON   : {JSON_FILE}")
    log.info("=" * 60)

    test_auth()
    test_contact()
    test_diagnosis()
    test_medications()
    test_allergies()
    test_vitals()
    test_log_feed()
    test_log_entry()
    test_appointments()
    test_ledger()
    test_payers()
    test_problem_list()
    test_users()
    test_put_documentation_validation()
    # New endpoints
    test_log_type_definition()
    test_data_form_definition()
    test_data_form()
    test_asmt_tx_plan_definition()
    test_asmt_tx_plan()
    test_payer_definition()
    test_service_definitions()
    test_service_details()
    test_tag_definition()
    test_program_definition()
    test_relationship_definition()
    test_academic_definition()
    test_academic_periods()
    test_academic_enrollment()
    test_academic_assignments()
    test_portal_entries()
    test_put_contact_validation()
    test_put_contact_relationship_validation()
    test_put_contact_datafield_validation()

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
                log.info(f"  [{r['status']}] {r['endpoint']} — {r['scenario']}")
                if r["error"]:
                    log.info(f"         {r['error']}")

    # ── Save JSON log ─────────────────────────────────────────────────────────
    json_output = {
        "run_id":  RUN_ID,
        "summary": totals,
        "total":   total,
        "results": [
            {**r, "response": r["response"]}
            for r in all_results
        ],
    }
    with open(JSON_FILE, "w") as f:
        json.dump(json_output, f, indent=2, default=str)

    log.info(f"\nFull JSON log saved to: {JSON_FILE}")
    log.info(f"Human log saved to    : {LOG_FILE}")


if __name__ == "__main__":
    main()
