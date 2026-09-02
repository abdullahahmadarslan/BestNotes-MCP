# BestNotes MCP Server — Technical Documentation (Developers' Guide)

---


## Summary

This project is a custom **Model Context Protocol (MCP) server** that connects the **BestNotes Electronic Health Record (EHR) system** to **Claude** (Anthropic's AI assistant). It allows clinical staff at DreamLife Treatment to query patient records, retrieve clinical data, and create documentation through natural language conversation in Claude — without leaving the chat interface or manually exporting data.

The server acts as a secure middleware layer between Claude and BestNotes. When a staff member asks Claude a question such as "Show me the medications for patient Jane Smith," Claude calls the appropriate MCP tool, which authenticates with BestNotes using HMAC-SHA256, retrieves the data in real time, and returns a structured, readable response.

**What this enables:**

- Retrieving full patient profiles, clinical snapshots, treatment plans, and activity logs by name or CID
- Searching patients by name, date of birth, modification date, or program
- Creating and co-signing notes on patient charts
- Reading and writing custom data form fields
- Fetching appointments, billing history, financial balances, and insurance payer information
- Looking up academic enrollment and assignment records for student patients
- Creating new contact records and linking related contacts

---


**Authentication flow:**

1. Claude initiates an OAuth 2.0 Authorization Code flow (with PKCE) against the MCP server.
2. The MCP server issues an access token, which Claude includes in subsequent requests.
3. For each tool call, the server generates a fresh HMAC-SHA256 signature using the BestNotes public/private key pair and the current UTC timestamp. This signature expires in 60 seconds and is regenerated on every request.

---

## Prerequisites

**To run the server locally (development):**

- Python 3.12 or higher
- A `.env` file in the project root containing:
  ```
  BESTNOTES_PUBLIC_KEY=your_public_key_here
  BESTNOTES_PRIVATE_KEY=your_private_key_here
  ```
- BestNotes API credentials (public key and private key) obtained from BestNotes Settings > APIs
- The server's IP address whitelisted in BestNotes Settings > APIs (required for all API calls to be accepted)

**To use the server in production (EC2):**

- The server is already deployed and running. No local setup is required for end users.
- Access is granted through the Claude connector already configured in the organization's account.


**To access via Claude:**

- A Claude account (claude.ai) on a plan that supports MCP connectors (Team or higher)
- The MCP connector has been added at the organization level in Claude, so it is available across all sub-accounts automatically. No individual setup is required per user.

---


## Available Tools (19 Total)

**15 read-only, 4 write.**

All read-only tools are annotated with `readOnlyHint: true` and will not modify any data. Write tools perform creates or updates and are clearly labeled below.

---

### Reference and Setup

**`get_definitions`** — read

Fetches reference catalogs used by other tools: note types, custom form field definitions, relationship codes, treatment plan IDs, program definitions, and academic terms. Call this first when you need valid IDs or option values before using another tool.

**`get_staff_list`** — read

Returns all active staff accounts with user IDs, full names, email addresses, and user types. Required before creating notes — every note needs a valid `userId` as the author. Also used to validate co-signers.

---

### Patient Discovery

**`search_patient`** — read

Searches for patients by first name, last name, date of birth, known CID list, or modification date. This is the entry point for any name-based workflow — use it first when you have a patient name but not a CID. Supports filtering by program, active status, SMS opt-in status, and linked contacts. Returns the CID needed by all other patient tools.

If multiple patients match, all candidates are returned with a `multiple_matches` flag — ask the user to clarify before proceeding.

**`get_patient_info`** — read

Fetches full demographic details for a patient by CID: name, date of birth, gender, address, phone, email, program enrollment history, and optionally linked or related contacts. Use `search_patient` first if you only have a name.

**`get_patient_summary`** — read

A comprehensive single-call patient profile that runs 10 sub-calls in parallel: demographics, diagnoses, medications, allergies, vitals, account balance, problem list, insurance payers, recent activity log, and upcoming appointments. Use this when a staff member needs a full picture of a patient at once. Returns partial results with a `warnings` list if any individual sub-call fails.

Parameters:
- `activity_lookback_days` (default: 90) — how many days of activity log to include
- `include_problem_details` (default: true) — include goals, objectives, and interventions per problem
- `include_inactive_payers` (default: false) — include terminated insurance payers

---

### Clinical Data

**`get_clinical_snapshot`** — read

Fetches a patient's current clinical status in one parallel call: ICD-10 diagnoses, current medications with dosage and frequency, allergies with severity and reaction type, and the clinical problem list. Optionally includes the latest vital signs.

**`get_problem_list`** — read

Fetches a patient's clinical problem list. With `include_details=true` (default), returns associated goals, objectives, interventions, responsible staff members, and target dates per problem. Can optionally include resolved or inactive problems.

**`get_treatment_plan`** — read

Fetches a patient's assessment and treatment plan with human-readable field labels. Calls the plan definition endpoint first to resolve all field labels and section names, then maps them onto the patient's actual values. Supports fetching a specific plan by ID (e.g. `MTP`, `ASMT35`, `ASMT38`) or all available plans at once. Available plan IDs for DreamLife: ASMT34, ASMT35, ASMT36, ASMT37, ASMT38, MTP, DS, ASMT27, ASMT28.

**`get_activity_log`** — read

Fetches chart activity entries — progress notes, assessments, group notes, and other logged entries. Supports filtering by patient CID, date range, and note type. When `fetch_content=true` (default), retrieves the full text content of each note. HTML-based entries (templates, group therapy summaries) are automatically stripped to readable plain text. Returns complete metadata including signers, signing dates, group session IDs, and related patient CIDs.

**`get_portal_entries`** — read

Fetches notes explicitly shared to a patient's family or guardian portal for a specific related contact. Identify the viewer by CID or email address. Note: DreamLife's BestNotes account does not currently use the portal sharing feature, so this tool is expected to return empty results.

---

### Notes

**`create_note`** — write

Creates a new note on a patient's chart. Supports:
- Basic notes with free-text content (`document_type="note"`)
- Template-type notes (BestNotes fills the structure — content is ignored for `T_` prefixed types)
- Group notes (`GN_` prefixed types, requires a group session ID)

Validates the `user_id` against the staff list before submitting. Accepts co-signers via `signer_list`. Returns the `logId` of the created note.

---

### Forms

**`get_form_data`** — read

Reads custom data form values for a patient. Available forms for DreamLife: Demographics (`*Demographics`), Portal Custom (`*Portal Custom`), and HR Info. Returns field labels and current values. Use `get_definitions(category="forms")` to see available forms and field IDs before writing.

**`update_form_data`** — write

Writes values to custom data form fields for a patient. Supports text, date, checkbox, select, and multi-select field types. Invalid field IDs return a non-fatal warning — valid fields in the same call are still saved.

---

### Appointments and Billing

**`get_appointments`** — read

Fetches calendar appointments by scope (`today`, `future`, `past`, a specific date, or a date range), or by modified-since date. Filter by patient CID or staff member. Returns appointment type, time, status labels (Checked-In, No Show, Cancelled, etc.), and provider.

**`get_billing_history`** — read

Fetches billed service transaction records for a patient: billing codes, charge amounts, deposits, refunds, discounts, units billed, and provider information. Supports filtering by created or modified date.

**`get_financial_info`** — read

Fetches a patient's financial summary: current account balance (positive = owes money, negative = credit on account) and insurance payers. Optionally includes authorization records showing approved versus used units per payer.

---

### Contacts and Relationships

**`register_patient`** — write

Creates a new contact record in BestNotes. Three contact types are supported:
- `client` — a patient (requires first name and last name)
- `regular` — a non-patient contact such as a family member or referral source (requires first name and last name)
- `business` — an organization (requires company name)

BestNotes will reject duplicate registrations within one hour if first name, last name, gender, and date of birth all match an existing contact. Returns the new contact's CID.

**`link_contacts`** — write

Creates a relationship between two existing contacts using a 3-letter relationship code (37 codes available — use `get_definitions(category="relationships")` to see all valid codes, e.g. `EMC` = Emergency Contact, `MTH` = Mother, `FND` = Friend). Supports one-way or two-way linking and optional flags such as `emergency_contact`, `guarantor`, `parent_guardian`, and `next_of_kin`. Returns the relationship record ID.

---

### Academic Records

**`get_academic_records`** — read

Fetches academic enrollment and assignment records for a student patient by year and term. Returns enrollment details, grades, and optionally individual assignment scores. Use `get_definitions(category="academic")` first to retrieve valid years and term IDs.

---

## Usage Guide

### Getting started in Claude

The MCP server has been added at the organization level in Claude. This means it is available in all sub-accounts — no individual setup is required per user.

To confirm the tools are loaded, open a Claude conversation in your browser and type:

```
List the BestNotes MCP tools available
```

You should see all 19 tools listed. If you see fewer than 19 or no tools, see the troubleshooting section below.

---

### Common workflows

**Look up a patient by name:**

```
Search for patient Jane Smith
```

Claude will call `search_patient` and return the matching contact(s) including their CID. If multiple patients match, Claude will ask you to clarify which one you mean.

**Get a full patient profile:**

```
Pull up patient [name or CID]
Show me everything we have on patient [name]
Give me a summary of patient [CID]
```

Claude will call `get_patient_summary`, which runs 10 parallel sub-calls and returns demographics, diagnoses, medications, allergies, vitals, balance, problem list, payers, recent activity, and upcoming appointments in one response.

**Review clinical data:**

```
What are the current diagnoses for [patient]?
Show me the meds and allergies for CID 571
```

Claude will call `get_clinical_snapshot`.

**Review a treatment plan:**

```
Show me the Master Treatment Plan for [patient]
What does the intake assessment say for CID 335?
```

Claude will call `get_treatment_plan` with the appropriate plan ID.

**Review recent notes:**

```
Show me the last 10 notes for [patient]
What was documented in May for patient [name]?
```

Claude will call `get_activity_log` with full text content fetched per note.

**Create a note:**

```
Create a progress note for patient [CID], authored by [staff name], content: [note text]
```

Claude will call `get_staff_list` to resolve the staff name to a user ID, then call `create_note`.

**Register a new patient:**

```
Register a new client named John Doe, DOB 1985-03-22, male
```

Claude will call `register_patient` and return the new CID.

---

### Date format guidance

Several tools accept date parameters. When Claude is calling tools on your behalf, it will handle date formatting automatically. If you need to pass dates directly:

- `since` and `modified` parameters accept RFC 2822 format: `Mon, 01 Jan 2024 00:00:00 UTC`
- `date_range` and `modified_between` accept two RFC 2822 dates as a list: `[start, end]`
- `dob`, `doa`, `dod` accept ISO format: `YYYY-MM-DD`

---

## Connecting to Claude

The MCP server is already connected at the organization level. For reference, the connection details are:

- **MCP server URL:** `https://3.146.215.229.nip.io/mcp`
- **Health check endpoint:** `https://3.146.215.229.nip.io/health`
- **Authentication:** OAuth 2.0 with PKCE (Authorization Code flow) — handled automatically by Claude

If a new user needs to connect, they should go to Claude account settings, navigate to Connectors or Integrations, and look for the BestNotes MCP connector already shared from the organization account.

**Note on future domain:** The current domain uses `nip.io`, a free wildcard DNS service. If DreamLife acquires a custom domain (e.g. `mcp.dreamlifetreatment.com`), the SSL certificate and connector URL can be updated. This is optional — the current setup is stable.

---

## Verifying the Integration

**Check the server is running (from any browser):**

```
https://3.146.215.229.nip.io/health
```

Should return: `{"status": "ok", "service": "bestnotes-mcp"}`

**Check tools are loaded in Claude:**

Open a Claude conversation and type:

```
List the BestNotes MCP tools available
```

You should see all 19 tools. If fewer appear, try reconnecting the MCP connector from Claude settings.

**If tools are not appearing:**

1. Go to Claude account settings and check if the BestNotes MCP connector is listed and shows as connected.
2. If it shows as disconnected, click reconnect — this will trigger a new OAuth flow.
3. If the connector is missing entirely, it may need to be re-added. The URL to add is `https://3.146.215.229.nip.io/mcp`.
4. If reconnecting does not help, check whether the EC2 server is running (see Operations section).

---

## Infrastructure

| Component | Detail |
|---|---|
| Cloud provider | AWS  |
| EC2 instance type | t3.small |
| Operating system | Ubuntu 24.04 LTS |
| Elastic IP | 3.146.215.229 (permanent — will not change on restart) |
| Domain | 3.146.215.229.nip.io (via nip.io free wildcard DNS) |
| SSL | Let's Encrypt (auto-renews every 90 days via certbot) |
| Reverse proxy | Nginx (handles SSL termination, forwards to port 8000) |
| Process manager | systemd (`bestnotes-mcp` service) |
| Secret storage | AWS Secrets Manager (secret name: `bestnotes/api-keys`) |
| Log monitoring | AWS CloudWatch Logs (log group: `bestnotes-mcp`) |


---

## Security

- **Credentials** — BestNotes API keys are stored in AWS Secrets Manager. They are not present in the source code or in any log output. The EC2 instance retrieves them at startup via an IAM role (`bestnotes-ec2-role`) with read-only access to the secret.
- **Authentication** — All external access to the MCP server requires a valid OAuth 2.0 access token issued by the server's built-in OAuth provider. Claude handles this automatically.
- **Transport** — All traffic between Claude and the MCP server is encrypted over HTTPS. All traffic between the MCP server and BestNotes is encrypted over HTTPS.
- **HMAC signatures** — Every BestNotes API call includes a freshly generated HMAC-SHA256 signature tied to the current UTC timestamp. Signatures expire after 60 seconds.
- **PHI in logs** — The server uses Python's standard `logging` module at INFO level. PHI is not logged. Raw BestNotes API responses are not written to logs.
- **OAuth token storage** — The in-memory OAuth provider stores tokens in memory. Tokens are invalidated when the service restarts. Users will be prompted to reconnect if the server is restarted.

---


## Operations and Maintenance

### Checking server status (on EC2 via SSH)

```bash
sudo systemctl status bestnotes-mcp
```

### Viewing live logs

```bash
sudo journalctl -u bestnotes-mcp -f
```

### Restarting the server

```bash
sudo systemctl restart bestnotes-mcp
```

### Deploying a code update

```bash
cd ~/bestnotes-mcp
git pull
sudo systemctl restart bestnotes-mcp
```

### Rotating BestNotes API keys

1. Generate new public/private key pair in BestNotes Settings > APIs.
2. Update the secret in AWS Secrets Manager:
   - Open the AWS Console > Secrets Manager > `bestnotes/api-keys`
   - Edit the secret values for `BESTNOTES_PUBLIC_KEY` and `BESTNOTES_PRIVATE_KEY`
3. Restart the server: `sudo systemctl restart bestnotes-mcp`
4. The server will load the new keys from Secrets Manager on startup.

### Checking CloudWatch logs

CloudWatch log group `bestnotes-mcp` streams syslog output from the EC2 instance in near real time. Access it from the AWS Console > CloudWatch > Log Groups > `bestnotes-mcp`.

### SSL certificate renewal

Let's Encrypt certificates expire every 90 days. Certbot is configured to auto-renew. To manually verify:

```bash
sudo certbot renew --dry-run
```

### Adding a new tool

1. Add the endpoint wrapper in `endpoints/` if a new BestNotes endpoint is needed.
2. Add the MCP tool function in the appropriate file under `tools/`, decorated with `@mcp.tool(annotations=...)`.
3. Import the tool module in `main.py` (the import registers the tool as a side effect).
4. Deploy the update using the standard deployment steps above.

---

## Caution — When Data Is Missing

If any tool returns empty or unexpected results, cross-check directly in the BestNotes software first. The data may exist in BestNotes but may not always be surfaced by the API — this has been observed and documented during testing across multiple tools.

If you confirm the data is present in BestNotes but the tool still returns nothing or incorrect data, that is a bug. Please report it with the following information:

- Patient CID
- Tool name
- What you expected to see
- What was actually returned

This allows the issue to be investigated and fixed quickly.
