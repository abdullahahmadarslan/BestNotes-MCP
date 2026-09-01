# BestNotes MCP Server — Project Plan

---

## Project Description

Build a custom Model Context Protocol (MCP) server that connects BestNotes EHR to Claude, enabling clinical staff to query patient data, summarize records, and automate documentation workflows through natural language conversation.

The server acts as a secure middleware layer: it authenticates with BestNotes using HMAC-SHA256, calls the relevant REST API endpoints, aggregates the responses, and exposes structured MCP tools that Claude can invoke during conversations. The server will be built in Python (FastAPI), deployed on AWS EC2, and connected to Claude via a custom MCP connector available on the Claude Team or Pro plan.

**Core goals:**
- Secure, HIPAA-aware access to BestNotes patient and clinical data
- Natural language querying of EHR records through Claude
- Automated documentation and note creation via conversation
- No manual data exports — everything is API-driven and real-time

---

## Milestones

| # | Milestone | Duration | Outcome |
|---|---|---|---|
| M1 | Requirements & Authentication | Week 1 (Days 1–3) | Auth module working, credentials verified |
| M2 | Core API Integrations | Week 1–2 (Days 3–7) | Key BestNotes endpoints integrated and tested |
| M3 | MCP Tool Layer | Week 2 (Days 8–10) | Claude-callable tools built on top of API integrations |
| M4 | Data Aggregation & Advanced Tools | Week 3 (Days 11–15) | Multi-endpoint tools combining data into rich outputs |
| M5 | Claude Connector & AWS Deployment | Week 4 (Days 16–20) | Live MCP server connected to Claude on AWS |
| M6 | Testing, QA & Handoff | Week 4 (Days 18–21) | End-to-end tested, documented, delivered |

---

## Stories

---

### M1 — Requirements & Authentication

**Story 1.1 — Project Setup**
As a developer, I need a clean project structure with environment config so that credentials and secrets are never hardcoded.
- Initialize Python project with FastAPI
- Set up `.env` for `BESTNOTES_PUBLIC_KEY`, `BESTNOTES_PRIVATE_KEY`
- Add `.gitignore` to exclude secrets
- Create folder structure: `/auth`, `/endpoints`, `/tools`, `/aggregators`

**Story 1.2 — HMAC Authentication Module**
As a developer, I need a reusable auth module that generates a fresh `apiKey`, `apiDate`, and `apiSignature` for every BestNotes API call.
- Implement `generate_auth_headers()` function using HMAC-SHA256
- Format `apiDate` as UTC RFC 2822: `Mon, 03 Jun 2019 22:02:58 UTC`
- Auto-regenerate on each request (expires in 1 minute)
- Write unit tests for signature generation

**Story 1.3 — Auth Validation & Connection Test**
As a developer, I need to confirm the credentials work against a live BestNotes endpoint before building further.
- Call `POST /api/v1/get/dataFormDefinition` as a smoke test
- Handle error responses: `"Invalid Request Timeframe"`, rate limit message
- Log success/failure clearly
- Document IP whitelisting requirement for client

---

### M2 — Core API Integrations

**Story 2.1 — Get Contact Integration**
As a developer, I need a wrapper for the `getContact` endpoint so patient demographic data can be fetched by CID, name, or date modified.
- Support params: `cidList`, `modified`, `firstName`, `lastName`, `dob`
- Support optional flags: `getRelated`, `getLevelOfCare`, `getSmsOptInStatus`
- Return structured Python dict

**Story 2.2 — Get Diagnosis Integration**
As a developer, I need a wrapper for `getDiagnosis` to fetch active diagnoses for one or more patients.
- Accept `cidList` array
- Return ICD-10 codes, descriptions, onset dates, status per patient

**Story 2.3 — Get Medications Integration**
As a developer, I need a wrapper for `getMedications` to fetch a patient's current medication list.
- Accept single `cid`
- Support optional `modified` date filter
- Return medication name, dosage, frequency, status, provider

**Story 2.4 — Get Allergies Integration**
As a developer, I need a wrapper for `getAllergies` to retrieve a patient's allergy records.
- Accept single `cid`
- Return allergy name, type, reaction, severity, status

**Story 2.5 — Get Log Feed & Log Entry Integration**
As a developer, I need wrappers for `getLogFeed` and `getLogEntry` to access the patient activity log.
- `getLogFeed`: support `modified`, `modifiedBetween`, `noteTypes`, `cid`
- `getLogEntry`: accept `logId`, return full content including HTML and group note `contactData[]`
- Handle `GN_` group note structure (cid=0 for group, per-patient CIDs for individual data)

**Story 2.6 — Get Vitals Integration**
As a developer, I need a wrapper for `getVitals` to retrieve vital sign records for a patient.
- Accept single `cid`
- Return BP, pulse, weight, BMI, temperature, oxygen, respiration

**Story 2.7 — Get Appointments Integration**
As a developer, I need a wrapper for `getAppointments` to fetch scheduled appointments.
- Support `scope` (today / future / past / date / date range) and `modified`
- Support `aspect` + `detail` (by user or by contact)
- Support `output` modes: raw and pretty
- Map status codes: 0=Un-Checked-In, 1=Checked-In, 2=Checked-Out, 3=No Show, 8=Rescheduled, 9=Cancelled

**Story 2.8 — Get Ledger Balance Integration**
As a developer, I need a wrapper for `getLedgerBalance` to retrieve a patient's current financial balance.
- Accept single `cid`
- Return balance (positive = patient owes, negative = owed to patient)

---

### M3 — MCP Tool Layer

**Story 3.1 — MCP Server Scaffold**
As a developer, I need a FastAPI-based MCP server that exposes tools Claude can invoke via the MCP protocol.
- Set up MCP server with tool registration
- Implement OAuth / token-based auth for the MCP connector endpoint
- Add request logging for all Claude-invoked tool calls

**Story 3.2 — Tool: `get_patient_info`**
As Claude, I need a tool to retrieve basic patient demographics so I can identify who I'm working with.
- Input: `cid` or `first_name` + `last_name`
- Calls: `getContact`
- Output: name, DOB, gender, contact info, program/level of care, providers, tags, active status

**Story 3.3 — Tool: `get_clinical_snapshot`**
As Claude, I need a tool to get a patient's current clinical status in one call.
- Input: `cid`
- Calls: `getDiagnosis` + `getMedications` + `getAllergies`
- Output: structured summary of diagnoses (with ICD-10), medications (with dosage/frequency), allergies (with severity)

**Story 3.4 — Tool: `get_activity_log`**
As Claude, I need a tool to retrieve recent activity log entries for a patient.
- Input: `cid`, optional `since` date, optional `note_types` filter
- Calls: `getLogFeed` → `getLogEntry` for each result
- Output: list of notes with title, date, author, status, content excerpt

**Story 3.5 — Tool: `get_appointments`**
As Claude, I need a tool to retrieve upcoming or past appointments for a patient or staff member.
- Input: `cid` or `user_id`, `scope` (today / future / past / date range)
- Calls: `getAppointments`
- Output: appointment list with type, time, status, provider

**Story 3.6 — Tool: `get_financial_info`**
As Claude, I need a tool to retrieve a patient's billing and insurance information.
- Input: `cid`
- Calls: `getLedgerBalance` + `getPayers` (with `includeAuths: true`)
- Output: current balance, active payers, authorizations (units available/used)

**Story 3.7 — Tool: `create_note`**
As Claude, I need a tool to create a basic note on a patient's chart.
- Input: `cid`, `user_id`, `note_content`, optional `document_date`
- Calls: `putDocumentation` with `documentType: "note"` and `content`
- Output: `logId` of the created note
- Validation: confirm user exists via `getUsers` before submitting

---

### M4 — Data Aggregation & Advanced Tools

**Story 4.1 — Tool: `get_patient_summary`**
As Claude, I need a comprehensive patient summary tool that combines all key data into a single structured output for quick review.
- Input: `cid`
- Calls: `getContact` + `getDiagnosis` + `getMedications` + `getAllergies` + `getVitals` + `getLedgerBalance`
- Output: full patient profile — demographics, clinical data, vitals, financial balance
- Designed to power the "Show me patient history" use case

**Story 4.2 — Tool: `get_treatment_plan`**
As Claude, I need a tool to retrieve a patient's assessment and treatment plan.
- Input: `cid`, optional `plan_id`
- Calls: `getAsmtTxPlanDefinition` (to resolve field labels) + `getAsmtTxPlan`
- Output: human-readable treatment plan with section labels, field labels, and values mapped together

**Story 4.3 — Tool: `get_problem_list`**
As Claude, I need a tool to retrieve a patient's clinical problem list with goals and objectives.
- Input: `cid`, optional `include_details` flag
- Calls: `getProblemList` with `includeDetails: true`
- Output: list of problems, each with objectives, interventions, goals, responsible staff, and target dates

**Story 4.4 — Aggregation Layer**
As a developer, I need a shared aggregation module that intelligently combines multiple API responses so tools don't duplicate logic.
- Build `aggregators/patient.py` with reusable combine functions
- Handle partial failures gracefully (one endpoint down shouldn't break the whole tool)
- Normalize date formats across endpoints (ISO 8601 vs legacy formats)

---

### M5 — Claude Connector & AWS Deployment

**Story 5.1 — AWS EC2 Setup**
As a developer, I need the MCP server deployed on a secure AWS EC2 instance accessible over HTTPS.
- Provision EC2 instance (t3.small or equivalent)
- Configure security groups (restrict inbound to HTTPS only)
- Set up HTTPS via Let's Encrypt or ACM
- Store secrets in AWS Secrets Manager or environment variables (not plaintext)

**Story 5.2 — MCP Connector Configuration**
As a Claude admin, I need to register the deployed MCP server as a connector in Claude so users can invoke tools in conversation.
- Add MCP server URL to Claude Team/Pro plan connector settings
- Configure OAuth token scoping per user
- Verify Claude can discover and invoke each registered tool

**Story 5.3 — IP Whitelisting**
As a developer, I need the EC2 server's static IP whitelisted in BestNotes so API calls are accepted.
- Confirm static/Elastic IP assigned to EC2
- Provide IP to client for whitelisting in BestNotes → Settings → APIs
- Verify whitelisting with a live test call

---

### M6 — Testing, QA & Handoff

**Story 6.1 — End-to-End Testing**
As a developer, I need to verify each MCP tool works correctly from a Claude conversation through to BestNotes data.
- Test each tool with real patient CIDs (provided by client)
- Verify correct data returned for each tool
- Test edge cases: inactive patients, missing data fields, rate limit handling

**Story 6.2 — Error Handling & Rate Limit Management**
As a developer, I need the server to handle API errors gracefully so Claude receives a useful message instead of a raw error.
- Handle `"Invalid Request Timeframe"` → auto-retry with fresh auth
- Handle `"Only 10 requests allowed per second"` → queue/backoff logic
- Return clean error messages to Claude for unknown CIDs or missing data

**Story 6.3 — Security Review**
As a developer, I need to confirm PHI is handled securely throughout the system.
- Confirm no PHI is logged in plaintext
- Confirm all BestNotes API calls go over HTTPS
- Confirm secrets are stored in environment variables / key vault, not code
- Confirm MCP connector token is scoped and not shared

**Story 6.4 — Documentation & Handoff**
As a project stakeholder, I need documentation so the client's team can operate and maintain the system.
- Document how to rotate BestNotes API keys
- Document how to add/remove MCP tools
- Document AWS architecture and monthly cost expectations
- Provide runbook for common issues
