# BestNotes MCP Server — Development Plan

## Context
The client (Daniel) needs a custom MCP server that bridges BestNotes EHR with Claude. The goal is to let clinical staff query patient data, summarize records, and create notes through natural language conversation. All existing context is documented in:
- `/home/dev/bestnotes_mcp/API_KNOWLEDGE_BASE.md` — full BestNotes API reference
- `/home/dev/bestnotes_mcp/PROJECT_PLAN.md` — project description, milestones, stories

This plan defines the exact development sequence across 6 milestones in ~4 weeks.

---

## Milestone 1 — Auth & Project Foundation (Days 1–3)

**Goal:** Working skeleton project with verified BestNotes authentication.

Steps:
1. Initialize FastAPI project under `/home/dev/bestnotes_mcp/`
2. Set up folder structure: `/auth`, `/endpoints`, `/tools`, `/aggregators`
3. Create `.env` for `BESTNOTES_PUBLIC_KEY`, `BESTNOTES_PRIVATE_KEY`
4. Build `auth/hmac.py` — `generate_auth_headers()` using `hmac` + `hashlib.sha256`
   - Format: `apiDate` as `"Mon, 03 Jun 2019 22:02:58 UTC"` (UTC RFC 2822)
   - Regenerate on every call — expires in 60 seconds
5. Smoke test: call `POST /api/v1/get/dataFormDefinition` to verify credentials
6. Handle known errors: `"Invalid Request Timeframe"`, rate limit `"Only 10 requests per second"`

**Done when:** Auth module generates valid signatures and smoke test returns form data.

---

## Milestone 2 — Core API Integrations (Days 3–7)

**Goal:** Python wrappers for all primary BestNotes endpoints.

Each wrapper lives in `/endpoints/`, calls `generate_auth_headers()`, posts to BestNotes, and returns a parsed Python dict.

| File | Endpoint | Key Params |
|---|---|---|
| `contact.py` | `get/contact` | `cidList`, `modified`, `firstName`, `lastName`, `dob`, optional flags |
| `diagnosis.py` | `get/diagnosis` | `cidList` (array) |
| `medications.py` | `get/medications` | `cid` (single), optional `modified` |
| `allergies.py` | `get/allergies` | `cid` (single), optional `modified` |
| `log_feed.py` | `get/logFeed` | `modified` or `modifiedBetween`, optional `noteTypes`, `cid` |
| `log_entry.py` | `get/logEntry` | `logId` (required) |
| `vitals.py` | `get/vitals` | `cid` (single) |
| `appointments.py` | `get/appointments` | `scope` or `modified`, optional `aspect`+`detail`, `output` |
| `ledger.py` | `get/ledgerBalance` | `cid` (single) |
| `payers.py` | `get/payers` | `cid` or `cidList`, optional `includeAuths`, `includeInactive` |
| `problem_list.py` | `get/problemList` | `cid`, optional `includeDetails` |
| `users.py` | `get/users` | optional `active` bool |
| `put_documentation.py` | `put/documentation` | `cid`, `userId`, `documentType`, optional `content` |

**Done when:** Each wrapper returns correctly structured data from a live BestNotes sandbox/test call.

---

## Milestone 3 — MCP Tool Layer (Days 8–10)

**Goal:** Claude-callable MCP tools built on top of the endpoint wrappers.

MCP server entry point: `main.py` using FastAPI + MCP SDK. Each tool registered with name, description, input schema.

| Tool | Wraps | Input |
|---|---|---|
| `get_patient_info` | `contact.py` | `cid` or `first_name`+`last_name` |
| `get_clinical_snapshot` | `diagnosis` + `medications` + `allergies` | `cid` |
| `get_activity_log` | `log_feed` + `log_entry` | `cid`, optional `since`, `note_types` |
| `get_appointments` | `appointments.py` | `cid` or `user_id`, `scope` |
| `get_financial_info` | `ledger` + `payers` | `cid` |
| `create_note` | `put_documentation` + `users` (validation) | `cid`, `user_id`, `content` |

OAuth / token auth middleware added to MCP server for Claude connector security.

**Done when:** Each tool invocable locally via MCP test client and returns expected output.

---

## Milestone 4 — Aggregation & Advanced Tools (Days 11–15)

**Goal:** Multi-endpoint tools that combine data into rich, summarized outputs.

New file: `aggregators/patient.py` — shared combine functions, date normalization, partial-failure handling.

| Tool | Wraps | Purpose |
|---|---|---|
| `get_patient_summary` | contact + diagnosis + medications + allergies + vitals + ledger | Full patient profile in one call |
| `get_treatment_plan` | `asmtTxPlanDefinition` + `asmtTxPlan` | Human-readable plan with labels mapped to values |
| `get_problem_list` | `problemList` with `includeDetails: true` | Problems + goals + objectives + interventions |

Aggregation rules:
- Normalize dates: ISO 8601 (`YYYY-MM-DDTHH:MM:SS`) across all responses
- If one sub-call fails, return partial data with a `warnings[]` field — don't fail the whole tool
- Combine responses into a flat, labeled structure Claude can narrate clearly

**Done when:** `get_patient_summary` returns a complete, readable profile from a single tool call in Claude.

---

## Milestone 5 — AWS Deployment & Claude Connector (Days 16–20)

**Goal:** MCP server live on AWS, connected to Claude.

Steps:
1. Provision EC2 instance (t3.small, ~$10–20/month)
2. Assign Elastic IP — provide to client for BestNotes IP whitelisting
3. Configure HTTPS (Let's Encrypt or ACM)
4. Store `BESTNOTES_PUBLIC_KEY`, `BESTNOTES_PRIVATE_KEY` in AWS Secrets Manager
5. Deploy FastAPI app with `uvicorn` behind `nginx` reverse proxy
6. Register MCP server URL in Claude Team/Pro connector settings
7. Verify Claude can discover all tools via MCP handshake
8. Confirm BestNotes IP whitelist is active — run live end-to-end test from Claude

**Done when:** User types "show me patient history for [name]" in Claude and gets real BestNotes data back.

---

## Milestone 6 — Testing, QA & Handoff (Days 18–21)

**Goal:** System is stable, secure, and documented for handoff.

Steps:
1. End-to-end test each tool with real client-provided CIDs
2. Test edge cases: inactive patients, missing fields, expired auth (auto-retry), rate limits (backoff)
3. Security check: no PHI in logs, all calls HTTPS, secrets in vault, MCP token scoped
4. Write operations runbook: how to rotate keys, add tools, monitor server
5. Deliver to client with live demo

**Done when:** All tools pass QA, no PHI leaks in logs, client demo successful.

---

## Critical Files
- `/home/dev/bestnotes_mcp/API_KNOWLEDGE_BASE.md` — API reference
- `/home/dev/bestnotes_mcp/PROJECT_PLAN.md` — full story breakdown
- `bestnotes_mcp/auth/hmac.py` — to be created (auth core)
- `bestnotes_mcp/main.py` — to be created (MCP server entry point)
- `bestnotes_mcp/aggregators/patient.py` — to be created (data combining)

## Verification
- M1: Smoke test returns valid form definition from BestNotes
- M2: Each endpoint wrapper tested with a known CID
- M3: MCP tools invocable via local MCP test client
- M4: `get_patient_summary` returns full profile in one Claude conversation turn
- M5: Live Claude → MCP → BestNotes roundtrip on AWS
- M6: All tools pass QA checklist, security review signed off
