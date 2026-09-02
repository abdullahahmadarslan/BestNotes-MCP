# BestNotes MCP Server — Interview Prep

---

## Quick Revision Table — Read This Before Any Interview

| Topic | Key Facts |
|---|---|
| **What it is** | A custom MCP (Model Context Protocol) server that bridges Claude AI with BestNotes EHR so clinical staff can query patient data through plain English conversation |
| **The problem** | Employees needed heavy training on BestNotes UI, wasted time navigating menus, constant context-switching during patient calls, slow manual documentation |
| **The solution** | Claude calls our server's 19 tools in real time — staff just type natural language, no menus, no training on screens |
| **Language** | Python 3.12 |
| **Frameworks** | FastAPI (web server) + FastMCP (MCP tool registration) |
| **Authentication to BestNotes** | HMAC-SHA256 — regenerated fresh on every single API call (expires in 60 seconds) |
| **Authentication for Claude connector** | OAuth via in-memory `SimpleOAuthProvider` — issues short-lived bearer tokens |
| **Total MCP tools** | 19 Claude-callable tools |
| **Total API wrappers** | 34 BestNotes endpoint wrappers (all in `/endpoints/`) |
| **Total tests** | 156 — 75 endpoint tests + 81 tool tests, all hit real BestNotes API |
| **Golden rule for patient lookup** | Always `search_patient` first (gets CID), then everything else uses that CID — no tool hides a name lookup inside itself |
| **Parallel calls pattern** | `asyncio.gather(return_exceptions=True)` — individual failures become Exception objects, not crashes. `get_patient_summary` fires 10 calls at once |
| **Sync → Async bridge** | Endpoint wrappers are sync (`httpx.post`). Tools are `async def`. Bridge: `run_in_executor(None, ...)` runs sync code in a thread pool |
| **Response envelope** | Always `{ok, data, warnings}` on success or `{ok, error, error_code, warnings}` on failure — tools never raise exceptions to Claude |
| **Rate limit gotcha** | BestNotes returns HTTP 200 (not 429) on rate limit — error is in the JSON body. Detected by string match, retries once after 1.1s |
| **Bug 1** | Form data nested at `forms[].contactData[].fieldValues[]` not `forms[].fieldValues[]` — extra wrapper layer missed |
| **Bug 2** | Activity log content was `logContent` key not `content` — plus HTML stripping pipeline needed for plain text |
| **Bug 3** | Treatment plan field labels had raw HTML entities — added `html.unescape()` + regex tag stripping |
| **Bug 4** | FastMCP hijacks root logger on import — `logging.basicConfig()` becomes a no-op. Fixed with named logger + `propagate=False` |
| **Bug 5** | `mcp[cli]` installs `starlette==1.0.0` — required `fastapi>=0.136.0` to be compatible |
| **Bug 6** | BestNotes academic endpoint returns HTTP 500 for accounts with no academic data — wrapped in `safe_gather` so it becomes a warning |
| **Two-phase pattern** | `get_treatment_plan` and `get_form_data`: fetch definition first to build `{fieldId → label}` map, then fetch patient data and merge — so Claude sees readable labels not raw IDs |
| **Infrastructure** | AWS EC2 (t3.small), Docker container, ECR (private registry), Secrets Manager for credentials |
| **Terraform** | Manages EC2, Elastic IP, security groups, ECR repo, IAM roles for EC2 and GitHub Actions |
| **CI/CD** | GitHub Actions — push to `main` → run 156 tests → build Docker image → push to ECR → SSH into EC2 → pull image → restart container → health check |
| **GitHub Actions auth to AWS** | OIDC (OpenID Connect) — no long-lived AWS keys stored in GitHub. GitHub gets a short-lived token to assume an IAM role |
| **Security layers** | HMAC auth per request, Secrets Manager (no keys in code), EC2 IAM role (no keys on server), IP whitelist (BestNotes only accepts calls from our Elastic IP), HTTPS only |
| **PHI safety** | INFO logs show only `[tool_name] cid=479` — no patient names or values. Test log files kept locally |
| **Deployment** | EC2 → Elastic IP (static) → given to BestNotes admin for IP whitelisting → Nginx reverse proxy → Docker container on port 8000 |

---

## The Problem

BestNotes is an Electronic Health Record (EHR) system — a specialized database for healthcare clinics storing patients, diagnoses, medications, notes, appointments, billing, and more.

**Three real problems:**

1. **Training burden** — A founding member flagged this directly: staff needed weeks of training to know where every screen lived. New hires were slow, experienced staff wasted time.
2. **Context switching** — Clinicians in patient calls had to switch tabs, navigate to the right screen, find the record, read it, switch back. Constantly broke focus.
3. **Documentation time** — Creating notes required logging in, navigating, finding the right note type, filling structured fields — for every single documentation task.

---

## The Solution

We built a **Model Context Protocol (MCP) server** that sits between Claude (the AI) and BestNotes.

**What is MCP?** An open standard by Anthropic that lets AI models call external tools during a conversation. Our server registers 19 tools. When staff ask Claude a question, Claude decides which tools to call, our server fetches real-time data from BestNotes, and Claude writes a human-readable response.

**Result:** Staff type plain English. No menus. No navigation. No software training needed.

---

## System Architecture

```
Clinical Staff (Claude App)
        │  Natural language
        ▼
   Claude AI
   Understands intent → decides which tools to call
        │  MCP Protocol (HTTP + Server-Sent Events)
        ▼
BestNotes MCP Server  ← AWS EC2, HTTPS, Docker
   ┌─────────────────────────────────────────┐
   │  FastAPI + FastMCP — 19 registered tools│
   │  ┌──────────┐ ┌──────────┐ ┌─────────┐ │
   │  │ Patient  │ │ Clinical │ │ Finance │ │
   │  │  Tools   │ │  Tools   │ │  Tools  │ │
   │  └──────────┘ └──────────┘ └─────────┘ │
   │         Aggregator Layer                │
   │   (parallel calls, partial-failure)     │
   │         HMAC-SHA256 Auth                │
   │      (regenerated every request)        │
   └─────────────────────────────────────────┘
        │  HTTPS POST (authenticated JSON body)
        ▼
BestNotes REST API (api.bestnotes.com)
   34 endpoints — all HTTPS POST
        │
        ▼
BestNotes EHR Database
```

**How a real request flows — "pull up John Smith":**

1. Claude calls `search_patient(first_name="John", last_name="Smith")`
2. Our server: generate HMAC → POST to BestNotes contact endpoint → normalize response → return contacts with CID numbers
3. If 1 match: Claude takes the CID. If multiple matches: Claude asks user to clarify — never guesses
4. Claude calls `get_patient_summary(cid=1247)` — fires 10 parallel API calls simultaneously
5. Aggregator packages all results, partial failures become warnings
6. Claude formats into readable natural language — staff sees full patient profile

---

## All 19 MCP Tools

### Patient Tools (`tools/patient.py`)
| Tool | Type | What it does |
|---|---|---|
| `search_patient` | READ | Entry point for name-based workflows. Resolves CID. Always call this first with a name. Returns `multiple_matches` flag. |
| `get_patient_info` | READ | Full demographics for a known CID |
| `get_patient_summary` | AGGREGATED | 10 parallel calls: demographics, diagnoses, medications, allergies, vitals, balance, problem list, payers, activity log, appointments |
| `register_patient` | WRITE | Creates a new contact record. Types: client, regular, business |
| `link_contacts` | WRITE | Links two contacts with a relationship code (MTH=Mother, FTH=Father, EMC=Emergency Contact) |

### Clinical Tools (`tools/clinical.py`)
| Tool | Type | What it does |
|---|---|---|
| `get_clinical_snapshot` | AGGREGATED | Concurrent: diagnoses (ICD-10) + medications + allergies + optional vitals + optional problem list |
| `get_problem_list` | READ | Clinical problems with goals, objectives, interventions, responsible staff, target dates |
| `get_treatment_plan` | AGGREGATED | Two-phase: fetch definition (field label map) → fetch patient data → merge. Returns readable "Presenting Problem: ..." |

### Notes Tools (`tools/notes.py`)
| Tool | Type | What it does |
|---|---|---|
| `get_activity_log` | READ | Fetches log entries, optionally with full text (HTML stripped to plain text). Requires date range. |
| `create_note` | WRITE | Validates staff userId first, then creates note on patient chart. Returns logId. |

### Other Tools
| Tool | Type | What it does |
|---|---|---|
| `get_appointments` | READ | By scope (today/future/past/date range) or modification date. Maps status codes to labels. |
| `get_financial_info` | AGGREGATED | Concurrent: account balance + insurance payers + authorization records |
| `get_billing_history` | READ | Service transaction records — billing codes, charges, deposits |
| `get_form_data` | READ | Custom form field values with human-readable labels mapped in |
| `update_form_data` | WRITE | Sets form fields. Value formats: text, date (YYYY-MM-DD), checkbox (1/0), multi-select (caret-delimited) |
| `get_academic_records` | AGGREGATED | Enrollment + assignment grades for student patients |
| `get_staff_list` | READ | Staff roster with userId — required before calling `create_note` |
| `get_definitions` | READ | One tool, 9 categories: note_types, programs, relationships, payers, tags, forms, service_codes, treatment_plans, academic |
| `get_portal_entries` | READ | Notes shared to a patient's family/guardian portal |

---

## Key Technical Decisions

### 1. Sync wrappers bridged into async via thread pool
All 34 endpoint wrappers use `httpx.post()` (synchronous). FastMCP tools must be `async def`. Bridge: `run_sync()` utility wraps each blocking call in `asyncio.run_in_executor(None, ...)`. Keeps endpoint code simple and testable without async complexity.

### 2. Parallel calls with partial failure tolerance
`safe_gather = asyncio.gather(return_exceptions=True)` — fires all coroutines simultaneously. Failures become Exception objects in the result list instead of crashing everything. Aggregator checks `isinstance(result, Exception)` per position, adds to `warnings[]`, returns partial data.

### 3. HMAC auth regenerated per request — never cached
BestNotes timestamps expire in 60 seconds. `generate_auth_headers()` calls `datetime.utcnow()` fresh every time. No caching possible. Entire class of "expired signature" bugs prevented.

### 4. FastMCP singleton pattern
One `FastMCP("bestnotes_mcp")` instance in `tools/_mcp.py`. All tool files import it and register with `@mcp.tool()`. `main.py` imports all tool modules as side effects to trigger registration, then mounts via `app.mount()`.

### 5. Standard response envelope — never raise exceptions to Claude
Every tool returns `{ok, data, warnings}` or `{ok, error, error_code, warnings}`. Claude reads `ok` field. Tools never raise unhandled exceptions. Error codes: `PATIENT_NOT_FOUND`, `INVALID_INPUT`, `INVALID_USER`, `UPSTREAM_ERROR`.

### 6. Definition → Data two-phase pattern
BestNotes uses opaque field IDs. Tools like `get_treatment_plan` and `get_form_data` fetch the definition endpoint first to build `{fieldId → human label}` map, then fetch patient data and merge. Claude sees readable labels not raw IDs.

### 7. Rate limit retry
BestNotes returns HTTP 200 (not 429) on rate limit — error message in JSON body: `"Only 10 requests allowed per second"`. `_post()` detects this by string match, raises RuntimeError. `wrap_endpoint_call` catches it, sleeps 1.1s, retries once.

### 8. Pydantic v2 validation on every tool
All inputs validated before any API call. `extra="forbid"` rejects unknown fields. `model_validator` enforces cross-field rules (e.g. `since` OR `date_range`, not both). Invalid input returns `INVALID_INPUT` without touching BestNotes.

### 9. Pre-write user validation in create_note
Before any write call, fetches full staff list and checks the provided `user_id` exists. Returns `INVALID_USER` if not found — BestNotes never sees the call. Safety gate before destructive action.

---

## Real Bugs Faced & Fixed

**Bug 1 — Form data nested one level too deep**
- Expected: `forms[].fieldValues[]`
- Actual: `forms[].contactData[].fieldValues[]` — extra wrapper layer
- Fix: Added inner loop over `contactData` before accessing `fieldValues`

**Bug 2 — Activity log content had wrong key name**
- Expected: `entry.get("content")`
- Actual: key was `logContent` — content came back empty every time
- Fix: Corrected key. Also discovered content is raw HTML — built stripping pipeline: remove HTML comments → `<br>` to newlines → strip tags → unescape entities → normalize whitespace

**Bug 3 — Treatment plan labels had raw HTML**
- Labels like `<span>Presenting Problem</span>` instead of `Presenting Problem`
- Also response path was `data.asmtTxPlan.details.{cid}.planDetails[]` — CID was a dynamic dict key, not an array index
- Fix: `_clean()` helper with `html.unescape()` + regex. For path: iterate `.values()` instead of direct key access

**Bug 4 — FastMCP hijacked the root logger**
- `FastMCP` configures root logger on import → `logging.basicConfig()` becomes a no-op → test logs disappeared
- Fix: Named logger with `propagate=False` + direct `FileHandler` attached — bypasses root logger entirely

**Bug 5 — Starlette version conflict**
- `mcp[cli]` pulled in `starlette==1.0.0` incompatible with older FastAPI
- Fix: Pinned `fastapi>=0.136.0` in `requirements.txt`

**Bug 6 — Academic endpoint returns HTTP 500 for no data**
- `eduEnrollment` returns 500 (not empty array) for accounts with no academic module
- Fix: Wrapped all paths in `safe_gather` — upstream 500 becomes a partial-success warning

**Bug 7 — BestNotes rate limit returns HTTP 200**
- A standard `raise_for_status()` check misses this completely
- Fix: Parse response body, match `"Only 10 requests"` string, raise RuntimeError, catch and retry after 1.1s

---

## Use Case Examples

**Pull up a patient:**
> "Show me Jane Doe's record"
→ `search_patient` → gets CID → `get_patient_summary` → 10 parallel calls → full profile in one response

**Clinical question:**
> "What meds is patient 479 on and any drug allergies?"
→ `get_clinical_snapshot(cid=479)` → 3 parallel calls → diagnoses + medications + allergies

**Create a note:**
> "Create a progress note for patient 479 saying [content]"
→ `get_staff_list` → validate userId → `create_note` → returns logId

**Register + link:**
> "Register Robert Chen, then link his mother Sarah (CID 803) as emergency contact"
→ `register_patient` → new CID 1309 → `get_definitions(category='relationships')` → `link_contacts(primary=1309, related=803, code='MTH', emergency_contact=True)`

**Financial check:**
> "What's the insurance and balance for patient 479?"
→ `get_financial_info(cid=479)` → concurrent: ledger balance + payers + authorizations

---

## Terraform — What It Is & What It Manages

**Terraform** is a CLI tool you install on your laptop. You describe what AWS infrastructure you want in `.tf` files, run `terraform apply`, and it creates everything. Infrastructure as code — version-controlled, reproducible.

**What our Terraform manages:**

| File | Creates |
|---|---|
| `ec2.tf` | EC2 instance (t3.small), security group (HTTPS + SSH + HTTP), Elastic IP with `prevent_destroy` |
| `ecr.tf` | Private Docker registry (ECR), lifecycle policy to keep only last 5 images |
| `iam.tf` | EC2 instance role — allows container to pull from ECR + read Secrets Manager, no credentials on disk |
| `iam_cicd.tf` | GitHub Actions OIDC role — keyless auth, no long-lived AWS keys stored in GitHub |
| `main.tf` | AWS provider, uses default VPC |
| `variables.tf` | All config variables in one place |
| `templates/user_data.sh` | Bootstraps EC2 on first boot: installs Docker + Nginx, configures reverse proxy |

**Run Terraform once to set up AWS:**
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # fill in key_name and github_repo
terraform init    # downloads AWS plugin
terraform plan    # preview what it will create
terraform apply   # creates everything, type "yes"
```

**Outputs after apply:**
- `elastic_ip` — give to BestNotes admin for IP whitelisting
- `ecr_repository_url` — your private Docker registry
- `github_actions_role_arn` — add as GitHub secret

---

## CI/CD Pipeline — GitHub Actions

Two workflow files in `.github/workflows/`:

### `ci.yml` — Runs on every PR and non-main branch push
- Installs Python 3.12
- Runs 156 tests against real BestNotes API
- No deploy

### `deploy.yml` — Runs on every push to `main`

**Three jobs run in sequence:**

**Job 1 — Test**
- Installs deps, runs all 156 tests
- Must pass before anything else runs

**Job 2 — Build**
- Authenticates to AWS via OIDC (no stored AWS keys — GitHub gets a short-lived token)
- Builds Docker image tagged with the git commit SHA
- Pushes to ECR with two tags: `sha` (permanent) and `latest`

**Job 3 — Deploy**
- SSHes into EC2
- Logs into ECR from the server
- Pulls the new image
- Stops old container, starts new one with `--restart unless-stopped`
- Hits `/health` — if it fails, stops container immediately (auto-rollback)
- Prunes old images

**GitHub secrets needed:**
| Secret | Where it comes from |
|---|---|
| `AWS_ROLE_ARN` | `terraform output github_actions_role_arn` |
| `EC2_HOST` | `terraform output elastic_ip` |
| `EC2_SSH_KEY` | Contents of your `.pem` file |
| `BESTNOTES_PUBLIC_KEY` | Your BestNotes key (for running tests in CI) |
| `BESTNOTES_PRIVATE_KEY` | Your BestNotes key (for running tests in CI) |
| `MCP_SERVER_URL` | `https://your-domain.com` (for OAuth) |

---

## Complete Deployment Steps — In Order

```
1. Install Terraform on laptop        → terraform --version
2. Install + configure AWS CLI        → aws configure
3. Create EC2 Key Pair in AWS Console → EC2 → Key Pairs → save .pem file
4. Create Secrets Manager secret      → aws secretsmanager create-secret ...
5. Fill in terraform.tfvars           → key_name, github_repo
6. terraform init + plan + apply      → creates all AWS infrastructure
7. Note the 3 Terraform outputs       → elastic_ip, ecr_repo_url, role_arn
8. Give Elastic IP to BestNotes admin → for API IP whitelisting
9. Push code to GitHub                → git push origin main
10. Add 6 secrets to GitHub           → Settings → Secrets → Actions
11. Push to main again                → triggers first full pipeline run
12. Watch GitHub Actions tab          → Test → Build → Deploy → Health check
13. curl http://ELASTIC_IP/health     → {"status":"ok","service":"bestnotes-mcp"}
14. Register server in Claude         → Team settings → MCP Connectors → add URL
```

**After setup, every future deploy is just:**
```bash
git push origin main
# Pipeline runs automatically — live in ~3 minutes
```

---

## Interview Questions & Answers

**Q: What is an MCP server?**
MCP (Model Context Protocol) is an open standard by Anthropic that lets Claude call external tools during a conversation. Our server registers 19 tools — Claude invokes them by name, we fetch real-time BestNotes data, and Claude writes a human-readable response. Staff never touch BestNotes UI directly.

**Q: How does HMAC authentication work?**
Every API call includes three fields: the public API key, the current UTC timestamp (RFC 2822 format), and a signature — which is the HMAC-SHA256 hash of that timestamp using the private key. The signature expires after 60 seconds, so we regenerate it on every single request. Never cached.

**Q: How do you make multiple API calls at once without blocking?**
Endpoint wrappers are synchronous, so `run_in_executor(None, ...)` runs each one in a thread pool. Multiple calls fire simultaneously via `asyncio.gather(return_exceptions=True)`. The `return_exceptions=True` is critical — individual failures become Exception objects in the results list instead of crashing everything. We check each result, put failures in `warnings[]`, return partial data.

**Q: What was the hardest bug?**
The activity log content bug. Tool returned empty content even though the API call succeeded. Added response logging, found BestNotes uses `logContent` not `content` as the key. Fixing that revealed the next problem — content was raw HTML. Built a full stripping pipeline: remove HTML comments → convert `<br>` to newlines → strip tags → unescape HTML entities → normalize whitespace. Two bugs behind one symptom.

**Q: What is Terraform and why did you use it?**
Terraform is infrastructure-as-code — you describe AWS resources in `.tf` files and it creates them. We use it to manage EC2, Elastic IP, security groups, ECR, and IAM roles. The benefit: the entire infrastructure is version-controlled and reproducible. Spinning up a new environment or recovering from a failure is one command instead of hours of manual clicking.

**Q: How does GitHub Actions deploy without storing AWS credentials?**
We use OIDC (OpenID Connect). GitHub Actions gets a short-lived token from AWS's identity service, uses it to assume an IAM role that only has ECR push permissions, and that token expires automatically. No long-lived `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` stored as GitHub secrets. This is the recommended AWS approach for CI/CD in 2024+.

**Q: How did you keep patient data secure?**
Five layers: (1) All BestNotes calls are HTTPS. (2) Credentials in AWS Secrets Manager — not in code or files. (3) EC2 has an IAM instance role — no credentials on disk, the container uses temporary credentials from AWS metadata service. (4) BestNotes requires IP whitelisting — only our Elastic IP can call the API. (5) INFO logs show only `[tool_name] cid=479` — no patient names or field values ever logged.

**Q: Why are endpoint wrappers synchronous if the tools are async?**
Deliberate choice. Synchronous wrappers are simpler to write, test, and reason about — pure functions that take parameters and return a dict. Making them async would require `httpx.AsyncClient` with context managers and more complex lifecycle management. The `run_in_executor` bridge is one line and works transparently. The 34 endpoint files are clean and isolated.

**Q: What would you improve with more time?**
(1) Cache definition endpoints — form schemas, plan structures, note types rarely change, a TTL cache reduces API calls significantly. (2) Persistent OAuth store — current in-memory provider loses tokens on restart, Redis would fix this. (3) Stream partial results from aggregated tools — instead of waiting for all 10 parallel calls to finish, stream results as they arrive. (4) Structured audit logging to CloudWatch — track which tools were called with which CIDs, for HIPAA compliance, without logging PHI.
