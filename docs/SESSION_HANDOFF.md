# BestNotes MCP Server — Session Handoff Document

**Date written:** 2026-05-08  
**Repo path:** `/home/dev/bestnotes_mcp/`  
**Purpose:** Complete context for resuming this project in a new Claude session.

---

## 1. What This Project Is

A custom **MCP (Model Context Protocol) server** that bridges the **BestNotes EHR system** with Claude. It lets clinical staff query patient data, create notes, and manage records through natural language in Claude — instead of manually navigating the BestNotes web UI.

The server exposes **19 Claude-callable tools** via FastMCP, mounted alongside a FastAPI `/health` endpoint. When Claude is connected to this MCP server, staff can say things like "show me patient history for John Smith" and Claude will call the right tools, stitch together data from multiple BestNotes API endpoints, and return a readable answer.

**BestNotes API:** REST over HTTPS, all POST requests, HMAC-SHA256 auth that expires every 60 seconds, rate limit of 10 requests/second.

---

## 2. Milestone Status

| Milestone | Description | Status |
|---|---|---|
| M1 — Auth | HMAC auth, `.env` setup, smoke test | ✅ COMPLETE |
| M2 — Endpoint Wrappers | All 34 BestNotes API endpoint wrappers | ✅ COMPLETE |
| M3 — MCP Tool Layer | All 19 Claude-callable tools via FastMCP | ✅ COMPLETE |
| M4 — Aggregation | `get_patient_summary` parallel-gather, utils refactor | ✅ COMPLETE |
| M5 — AWS Deployment | EC2, HTTPS, Secrets Manager, Claude connector | ⏳ NOT STARTED |
| M6 — QA & Handoff | End-to-end QA, security review, runbook | ⏳ NOT STARTED |

**Test results as of 2026-05-08:**
- `tests/test_endpoints.py` — 75 tests, 75 PASS
- `tests/test_tools.py` — 81 tests, 81 PASS

---

## 3. Repository Structure

```
/home/dev/bestnotes_mcp/
├── main.py                    ← FastAPI app + MCP mount + /health endpoint
├── requirements.txt           ← fastapi, uvicorn, python-dotenv, httpx, mcp[cli]
├── .env                       ← BESTNOTES_PUBLIC_KEY, BESTNOTES_PRIVATE_KEY (not in git)
├── venv/                      ← Python venv (Python 3.12)
│
├── auth/
│   ├── hmac_auth.py           ← generate_auth_headers() — HMAC-SHA256 signature, expires 60s
│   └── smoke_test.py          ← sanity check: calls one endpoint to verify credentials
│
├── endpoints/                 ← 34 synchronous BestNotes API wrappers (all use _post())
│   ├── base.py                ← _post(path, payload) — adds auth, raises on HTTP/API errors
│   ├── contact.py             ← get_contact()
│   ├── diagnosis.py           ← get_diagnosis()
│   ├── medications.py         ← get_medications()
│   ├── allergies.py           ← get_allergies()
│   ├── vitals.py              ← get_vitals()
│   ├── problem_list.py        ← get_problem_list()
│   ├── log_feed.py            ← get_log_feed()
│   ├── log_entry.py           ← get_log_entry()
│   ├── log_type_definition.py ← get_log_type_definition()
│   ├── appointments.py        ← get_appointments()
│   ├── ledger.py              ← get_ledger_balance()
│   ├── payers.py              ← get_payers()
│   ├── payer_definition.py    ← get_payer_definition()
│   ├── asmt_tx_plan.py        ← get_asmt_tx_plan()
│   ├── asmt_tx_plan_definition.py ← get_asmt_tx_plan_definition()
│   ├── data_form.py           ← get_data_form()
│   ├── data_form_definition.py ← get_data_form_definition()
│   ├── service_details.py     ← get_service_details()
│   ├── service_definitions.py ← get_service_definitions()
│   ├── tag_definition.py      ← get_tag_definition()
│   ├── program_definition.py  ← get_program_definition()
│   ├── relationship_definition.py ← get_relationship_definition()
│   ├── users.py               ← get_users()
│   ├── academic_definition.py ← get_academic_definition()
│   ├── academic_periods.py    ← get_academic_period_definition()
│   ├── academic_enrollment.py ← get_academic_enrollment()
│   ├── academic_assignments.py ← get_academic_assignments()
│   ├── portal_entries.py      ← get_portal_entries()
│   ├── put_contact.py         ← put_contact() — CREATE new contact (not update)
│   ├── put_contact_relationship.py ← put_contact_relationship()
│   ├── put_contact_datafield.py ← put_contact_datafield() — update custom form fields
│   ├── put_documentation.py   ← put_documentation() — create note/chart entry
│   └── put_file.py            ← put_file() — attach file to a note
│
├── aggregators/
│   ├── utils.py               ← ALL generic utilities (see section 6)
│   └── patient.py             ← build_patient_summary() only — imports from utils
│
├── tools/
│   ├── _mcp.py                ← FastMCP singleton: mcp = FastMCP("bestnotes_mcp")
│   ├── patient.py             ← search_patient, get_patient_info, get_patient_summary,
│   │                             register_patient, link_contacts
│   ├── clinical.py            ← get_clinical_snapshot, get_problem_list, get_treatment_plan
│   ├── notes.py               ← get_activity_log, create_note
│   ├── appointments.py        ← get_appointments
│   ├── financial.py           ← get_financial_info, get_billing_history
│   ├── forms.py               ← get_form_data, update_form_data
│   ├── academic.py            ← get_academic_records
│   ├── staff.py               ← get_staff_list
│   ├── definitions.py         ← get_definitions (9 categories, 1 tool)
│   └── portal.py              ← get_portal_entries
│
├── tests/
│   ├── test_endpoints.py      ← 75 tests, all endpoint wrappers, real API calls
│   ├── test_tools.py          ← 81 tests, all 19 tools, real API calls + validation
│   └── logs/                  ← .log and .json files from each test run
│
└── docs/
    └── SESSION_HANDOFF.md     ← this file
```

---

## 4. Environment & Running

### Prerequisites
```bash
cd /home/dev/bestnotes_mcp
# Activate venv
source venv/bin/activate   # or use venv/bin/python directly

# .env must exist with:
BESTNOTES_PUBLIC_KEY=<key>
BESTNOTES_PRIVATE_KEY=<key>
```

### Run the server
```bash
venv/bin/python main.py
# Starts on http://0.0.0.0:8000
# /health → {"status": "ok", "service": "bestnotes-mcp"}
# /mcp    → MCP protocol endpoint
```

### Inspect tools interactively (MCP dev UI)
```bash
venv/bin/mcp dev main.py
```

### Run tests
```bash
venv/bin/python tests/test_endpoints.py   # 75 tests, ~3-4 min
venv/bin/python tests/test_tools.py       # 81 tests, ~3-4 min
# Logs saved to tests/logs/
```

### Install dependencies (if starting fresh)
```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

---

## 5. Auth System (`auth/hmac_auth.py`)

BestNotes uses HMAC-SHA256 with a timestamp that expires after 60 seconds. The signature is regenerated on **every single API call** — not cached.

```python
api_date = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S UTC")
api_signature = hmac.new(
    BESTNOTES_PRIVATE_KEY.encode("utf-8"),
    api_date.encode("utf-8"),
    hashlib.sha256,
).hexdigest()
# Returns: {"apiKey": ..., "apiDate": ..., "apiSignature": ...}
```

This payload is merged into every request body alongside the domain-specific fields.

**Error strings to watch for from BestNotes:**
- `"Invalid Request Timeframe"` — signature expired (clock skew, or `apiDate` not regenerated)
- `"Only 10 requests"` — rate limit hit; back off 1+ second

---

## 6. Aggregators

### `aggregators/utils.py` — Generic utilities (imported by all tool files)

| Function | Purpose |
|---|---|
| `make_success(data, warnings)` | Returns `{ok: True, data: ..., warnings: []}` |
| `make_error(message, error_code, warnings)` | Returns `{ok: False, error: ..., error_code: ..., warnings: []}` |
| `wrap_endpoint_call(label, fn, *args, **kwargs)` | Sync endpoint call with one retry on rate limit; returns `(result, None)` or `(None, error_str)` |
| `run_sync(fn, *args, **kwargs)` | Bridges sync endpoint functions into async via `run_in_executor` |
| `safe_gather(*coros)` | `asyncio.gather(return_exceptions=True)` — concurrent calls, failures become Exceptions in results list |
| `normalize_date(raw)` | Any BestNotes date format → `YYYY-MM-DD` |
| `to_rfc2822(date_str)` | ISO / `YYYY-MM-DD` → RFC 2822 (required by some BestNotes params) |
| `extract_contacts(raw)` | Normalizes inconsistent `get_contact` response shapes into `list[dict]` |

### `aggregators/patient.py` — Patient-specific aggregation

Contains only `build_patient_summary(cid)` — fires 6 endpoint calls in parallel (contact, diagnosis, medications, allergies, vitals, ledger balance) and returns partial results + warnings on individual failures. Powers `get_patient_summary` tool.

---

## 7. The 19 MCP Tools

All tools return `{ok, data, warnings}` on success or `{ok, error, error_code, warnings}` on failure. Errors are **never raised as exceptions** — Claude reads the structured response.

**Error codes:** `PATIENT_NOT_FOUND`, `AMBIGUOUS_NAME`, `RATE_LIMIT`, `INVALID_USER`, `INVALID_INPUT`, `UPSTREAM_ERROR`

All tools use Pydantic v2 input validation (`extra='forbid'`, `Field()` descriptions). GET tools have `readOnlyHint=True`. Write tools have `readOnlyHint=False, destructiveHint=False`.

### Patient Tools (`tools/patient.py`)

#### `search_patient`
Entry point for any name-based workflow. Takes `first_name`, `last_name`, `dob`, `cid_list` (at least one required via `model_validator`). Returns contacts list with `multiple_matches` flag. If >1 match, Claude should ask the user to clarify before proceeding. **Always call this first when you only have a name.**

#### `get_patient_info`
Demographics for a known CID. Returns the full contact record. Use `search_patient` first if you only have a name.

#### `get_patient_summary` *(M4 aggregated)*
One call → full profile. Runs 6 BestNotes API calls concurrently via `build_patient_summary`: demographics, diagnoses, medications, allergies, vitals, account balance. Returns partial data + warnings if any sub-call fails.

#### `register_patient`
Creates a NEW contact. Pydantic validates: `contact_type` ∈ {client, regular, business}; `company` required for business; `first_name`+`last_name` required for client/regular. BestNotes rejects duplicates if same name+gender+DOB was created in the last hour.

#### `link_contacts`
Creates a relationship between two existing contacts. `relationship_code` is a 3-letter code from `get_definitions(category='relationships')` (e.g. `MTH`, `FTH`, `EMC`, `OTH`). When code is `OTH`, `relationship_other_name` is required (max 36 chars).

---

### Clinical Tools (`tools/clinical.py`)

#### `get_clinical_snapshot`
Concurrent fetch of diagnoses + medications + allergies. Optional `include_vitals=True` adds a 4th concurrent call. Returns partial data with warnings if any sub-call fails. Use for "what meds/allergies does this patient have?"

#### `get_problem_list`
Clinical problem list. With `include_details=True` (default): includes goals, objectives, interventions, responsible staff, target dates per problem.

#### `get_treatment_plan`
Two-phase: (1) fetch plan definition to build `{fieldId → field_label}` map, (2) fetch patient plan data and map labels. Returns human-readable `{field: "Presenting Problem", value: "..."}` pairs. If no plans configured for the account, returns `ok=True, plans=[], warnings=["No treatment plans configured..."]`.

---

### Notes Tools (`tools/notes.py`)

#### `get_activity_log`
Requires either `since` (RFC 2822 date) OR `date_range` ([start, end] RFC 2822 list) — not both. Optional `cid` filter, `note_types` filter, `fetch_content` (fetches full note body in parallel, capped at `max_entries`, default 10), `max_entries` (1-50). Returns feed entries with optional content.

#### `create_note`
**Write operation.** First validates `user_id` against `get_users()` — returns `INVALID_USER` if not found, before any write happens. Then calls `put_documentation`. `document_type` defaults to `"note"` (plain text). Template types (`T_xxxxx`) and group notes (`GN_xxxxx`) exist but `content` only works for basic note types.

---

### Remaining Tools

#### `get_appointments` (`tools/appointments.py`)
Scope options: `"today"`, `"future"`, `"past"`, `"all"`, or omit and provide `date_range` dict `{start, end}` or `since` RFC 2822 date. `model_validator` enforces mutual exclusivity. `output_format="pretty"` maps numeric status codes (0-9) to readable labels. Optional `cid` and `user_id` filters.

#### `get_financial_info` (`tools/financial.py`)
Concurrent fetch of ledger balance + payers. `include_auths=True` (default) also fetches insurance authorizations. `include_inactive_payers=False` (default) filters to active payers only.

#### `get_billing_history` (`tools/financial.py`)
Billed service transactions. Accepts at most one date filter: `since` (RFC 2822), `date_range` ([start, end]), or `created_since` (ISO date). `model_validator` enforces max 1.

#### `get_form_data` (`tools/forms.py`)
Fetches custom data form values. With `include_field_labels=True` (default): fetches definition concurrently and maps `fieldId → label` in output. `form_id=None` returns all forms.

#### `update_form_data` (`tools/forms.py`)
Sets custom form fields. `field_values` is a list of `{field_id, field_value}` dicts. Value format by field type: text=string, date=`YYYY-MM-DD`, checkbox=`"1"`/`"0"`, select=exact option string, multi-select=`"Opt1^Opt2^"` (caret-delimited with trailing caret).

#### `get_academic_records` (`tools/academic.py`)
Enrollment + optional assignment records for a student patient. `academic_year` and `academic_term` have `min_length=1` validation. `include_assignments=False` uses `safe_gather` for the single call so a BestNotes 500 becomes a partial-success warning rather than a hard error.

#### `get_staff_list` (`tools/staff.py`)
Staff roster. `active_only=True` (default). Returns simplified `{userId, name, email, type, permissionGroup}` list. Use this to find valid `userId` values before calling `create_note`.

#### `get_definitions` (`tools/definitions.py`)
Single tool covering 9 definition categories via a `category` Literal param:

| category | What it returns |
|---|---|
| `note_types` | Log/note type definitions (document types for create_note) |
| `programs` | Program IDs and names |
| `relationships` | Relationship codes (MTH, FTH, EMC, OTH, etc.) |
| `payers` | Insurance payer definitions |
| `tags` | Access tag definitions |
| `forms` | Custom data form schemas (field IDs, types, labels) |
| `service_codes` | Billing service codes. `include_fee_schedules=True` adds fee data |
| `treatment_plans` | Assessment/TX plan definitions |
| `academic` | Academic definitions + periods (concurrent fetch of both endpoints) |

#### `get_portal_entries` (`tools/portal.py`)
Portal notes shared to a patient's related contact. `client_cid` identifies the patient. Exactly one related-contact identifier required: `related_cid` OR `related_email` (model_validator enforces this).

---

## 8. Standard Response Envelope

Every tool returns one of these shapes:

```python
# Success
{"ok": True,  "data": {...},   "warnings": []}

# Partial success (aggregated tools — some sub-calls failed)
{"ok": True,  "data": {...partial...}, "warnings": ["medications: HTTPError: 500", ...]}

# Full failure
{"ok": False, "error": "Patient with CID 9999 not found.",
              "error_code": "PATIENT_NOT_FOUND", "warnings": []}
```

Claude reads the structured response — tools never raise exceptions that become protocol errors.

---

## 9. Key Design Decisions & Gotchas

### Sync-to-async bridging
All 34 endpoint wrappers are **synchronous** (use `httpx.post` with `timeout=20`). FastMCP tools must be `async def`. Bridge: `run_sync(fn, *args, **kwargs)` runs sync functions in a thread pool via `asyncio.get_event_loop().run_in_executor(None, ...)`.

### Parallel sub-calls
`safe_gather(*coros)` = `asyncio.gather(*coros, return_exceptions=True)`. Individual failures become Exception objects in the result list instead of aborting the whole gather. Aggregated tools check `isinstance(result, Exception)` and put a string in `warnings[]` while continuing with the rest of the data.

### Name→CID resolution pattern
`search_patient` is **always** the first call when you only have a name. All other tools take `cid: int` directly — no hidden name searches inside individual tools. If `search_patient` returns `multiple_matches=True`, Claude must ask the user to pick a patient before calling any other tool.

### FastMCP singleton
`tools/_mcp.py` holds the single `FastMCP("bestnotes_mcp")` instance. All tool files import `mcp` from there and register with `@mcp.tool()`. `main.py` imports all tool modules as side effects to trigger decorator registration, then mounts via `app.mount("/mcp", mcp.get_asgi_app())`.

### Logging — NO PHI at INFO level
Tool log lines at INFO show only: `[tool_name] cid=479` — no patient names, no field values. DEBUG level has response data. Log files in `tests/logs/` may contain PHI from real API responses — store securely.

### Rate limit retry
`wrap_endpoint_call` retries once after 1.1s if BestNotes returns the rate limit message. After one retry, returns `(None, "rate limit — retry exhausted")`. Tools using `safe_gather` will capture this as a partial failure + warning.

### Test logger fix
FastMCP configures the root logger when imported, making `logging.basicConfig()` a no-op. The test logger (`log = logging.getLogger(__name__)`) has `log.propagate = False` and its own `FileHandler`/`StreamHandler` attached directly — so test logs always write to file regardless of what FastMCP did to the root logger.

### Starlette version
`mcp[cli]` installs `starlette==1.0.0`. FastAPI must be `>=0.136.0` to support it. The `requirements.txt` pins this correctly.

### BestNotes academic 500s
The `eduEnrollment` endpoint sometimes returns 500 for accounts with no academic data. `get_academic_records` uses `safe_gather` for all code paths (including `include_assignments=False`) so upstream 500s become partial-success warnings instead of hard errors.

---

## 10. Endpoint Wrapper Conventions (`endpoints/`)

Every wrapper:
1. Imports `from endpoints.base import _post`
2. Maps Python snake_case params to BestNotes camelCase payload keys
3. Validates required params with `raise ValueError(...)` before any HTTP call
4. Returns the raw `dict` from `_post()` — no transformation

`_post(path, payload)`:
- Merges auth headers + payload into one JSON body
- Calls `httpx.post(url, json=body, timeout=20)`
- Calls `response.raise_for_status()` — raises `httpx.HTTPStatusError` on 4xx/5xx
- Checks response body for `"Invalid Request Timeframe"` and `"Only 10 requests"` and raises `RuntimeError` for those

---

## 11. What's Next — M5 (AWS Deployment)

Steps required:
1. **Provision EC2** — t3.small, us-east-1 (or wherever BestNotes allows IP whitelist)
2. **Assign Elastic IP** — give this IP to the BestNotes account admin to whitelist
3. **Store secrets in AWS Secrets Manager** — `BESTNOTES_PUBLIC_KEY`, `BESTNOTES_PRIVATE_KEY`
4. **Configure HTTPS** — Let's Encrypt via Certbot, or ACM + ALB
5. **Nginx reverse proxy** — proxy `/mcp` and `/health` to uvicorn on port 8000
6. **Systemd service** — so the server survives reboots
7. **Register MCP server in Claude** — Team/Pro settings → Connectors → add server URL
8. **Verify** — run a live end-to-end test from Claude: "show me patient summary for [name]"

The BestNotes sandbox CID `479` is known-good for testing all tools.

---

## 12. M6 — QA Checklist (for later)

- [ ] End-to-end test each of the 19 tools with real client-provided CIDs
- [ ] Test `create_note` with a real staff user ID (get from `get_staff_list`)
- [ ] Verify no PHI appears in server logs at INFO level
- [ ] Confirm all API calls go over HTTPS (check nginx config)
- [ ] Test key rotation: swap `.env` / Secrets Manager values, verify server keeps working
- [ ] Test rate limit handling: rapid burst of calls → auto-retry should smooth it out
- [ ] Confirm BestNotes IP whitelist is active before going live

---

## 13. File-by-File Import Map

```
main.py
  → imports tools.patient, tools.clinical, tools.notes, tools.appointments,
           tools.financial, tools.forms, tools.academic, tools.staff,
           tools.definitions, tools.portal    (side-effect: registers @mcp.tool decorators)
  → from tools._mcp import mcp
  → app.mount("/mcp", mcp.get_asgi_app())

tools/patient.py
  → from aggregators.patient import build_patient_summary
  → from aggregators.utils import extract_contacts, make_error, make_success, run_sync

tools/clinical.py, notes.py, financial.py, forms.py, academic.py
  → from aggregators.utils import make_error, make_success, run_sync, safe_gather

tools/appointments.py, portal.py
  → from aggregators.utils import make_error, make_success, run_sync

tools/staff.py, definitions.py
  → from aggregators.utils import make_success, make_error, run_sync

aggregators/patient.py
  → from aggregators.utils import extract_contacts, make_error, make_success, run_sync, safe_gather

all endpoints/
  → from endpoints.base import _post

endpoints/base.py
  → from auth.hmac_auth import generate_auth_headers, BESTNOTES_API_BASE
```

---

## 14. Test Suite Notes

### `tests/test_endpoints.py` (75 tests)
- Synchronous tests, direct endpoint calls
- `discovered` dict chains: `cid`, `cid2`, `plan_id`, `ayear`, `aterm` between tests
- Tests real API, so credentials in `.env` required
- Logs: `tests/logs/test_run_TIMESTAMP.{log,json}`

### `tests/test_tools.py` (81 tests)
- **Async** tests (`asyncio.run(main())`)
- Same `discovered` dict pattern: `cid`, `cid2`, `log_id`, `user_id`, `plan_id`, `form_id`
- `expect_invalid=True` → accepts any `ok=False` (for validation edge cases)
- `expect_not_found=True` → requires `ok=False, error_code="PATIENT_NOT_FOUND"`
- Logger has `propagate=False` + direct FileHandler (bypasses FastMCP root logger configuration)
- Logs: `tests/logs/test_tools_TIMESTAMP.{log,json}`
- One test (`search_patient` active filter) occasionally times out due to BestNotes latency — transient, not a code bug

---

## 15. Quick Reference — Starting a Work Session

```bash
# 1. Go to repo
cd /home/dev/bestnotes_mcp

# 2. Verify .env exists
cat .env   # should show BESTNOTES_PUBLIC_KEY and BESTNOTES_PRIVATE_KEY

# 3. Quick smoke test
venv/bin/python auth/smoke_test.py

# 4. Run full test suites to confirm clean baseline
venv/bin/python tests/test_endpoints.py
venv/bin/python tests/test_tools.py

# 5. Start server
venv/bin/python main.py

# 6. Test health
curl http://localhost:8000/health
```

---

*This document was generated at the end of the M1–M4 implementation session. M5 (AWS deployment) is the immediate next step.*
