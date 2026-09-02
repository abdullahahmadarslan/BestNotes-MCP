# BestNotes MCP Server — Project Write-Up

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Clinical Staff                             │
│                    (browser — claude.ai)                            │
└───────────────────────────┬─────────────────────────────────────────┘
                            │  Natural language question
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Claude (Anthropic)                           │
│                                                                     │
│  Interprets intent → selects MCP tool → formats response            │
└───────────┬─────────────────────────────────────────┬───────────────┘
            │  OAuth 2.0                              │  Tool call
            │  access token                           │  (HTTPS/JSON)
            ▼                                         ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   BestNotes MCP Server (AWS EC2)                    │
│                                                                     │
│  ┌──────────────┐   ┌──────────────┐   ┌────────────────────────┐   │
│  │  OAuth 2.0   │   │  19 MCP      │   │  BestNotes endpoint    │   │
│  │  Provider    │   │  Tools       │   │  wrappers (34 total)   │   │
│  │  (in-memory) │   │  (FastMCP)   │   │                        │   │
│  └──────────────┘   └──────┬───────┘   └──────────┬─────────────┘   │
│                            │                      │                 │
│                            └──────────────────────┘                 │
│                                       │                             │
│                          Builds request + generates                 │
│                          HMAC-SHA256 signature                      │
└───────────────────────────────────────┬─────────────────────────────┘
                                        │  HTTPS POST
                                        │  + HMAC signature
                                        ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     BestNotes API                                   │
│                                                                     │
│  Patient records, clinical data, notes, appointments, billing       │
└─────────────────────────────────────────────────────────────────────┘
```

**Data flow in plain terms:**

1. A staff member types a question into Claude in their browser.
2. Claude recognizes which BestNotes tool to call and sends the request to the MCP server, attaching its OAuth token to prove it is allowed to do so.
3. The MCP server validates the request, builds the BestNotes API call, and signs it with an HMAC-SHA256 signature generated fresh for that moment.
4. BestNotes processes the call and returns the raw data.
5. The MCP server formats the response into something readable and hands it back to Claude.
6. Claude presents the answer in plain language to the staff member.

---

## What Was Built and Why

DreamLife Treatment runs its patient records on BestNotes, a cloud-based electronic health record (EHR) system. Staff regularly need to pull up clinical information — diagnoses, medications, notes, treatment plans — but doing so through the BestNotes interface requires navigating several screens and tabs. The goal of this project was to let staff ask questions about patients in plain English through Claude, Anthropic's AI assistant, and get immediate, organized answers without leaving the chat window.

The technical mechanism that makes this possible is the Model Context Protocol (MCP). MCP is a standard that allows Claude to call external tools — essentially custom functions that fetch or write data — during a conversation. By building an MCP server that wraps the BestNotes API, Claude can look up a patient, pull clinical data, or create a note, all triggered by a simple staff request like "show me the current medications for Jane Smith."

---

## The Development Plan

The project was built in two phases.

**Phase 1 — Core infrastructure and read tools**

The first priority was standing up a working server with basic read capabilities. This involved:

- Setting up the FastMCP framework (a Python library for building MCP-compliant servers) and FastAPI as the underlying HTTP layer
- Building authenticated wrappers around the BestNotes API endpoints, handling the HMAC-SHA256 signing requirement that BestNotes uses to verify every incoming call
- Implementing the OAuth 2.0 authorization flow that Claude requires before it is allowed to call any external tool
- Writing the first set of tools: patient search, demographic lookup, clinical snapshot (diagnoses, medications, allergies), treatment plan retrieval, activity log, appointments, billing, forms, and staff/definitions lookup
- Deploying to AWS EC2 with Nginx as the reverse proxy

**Phase 2 — Expanded capabilities and bug fixes**

Once the server was running and connected to the organization's Claude account, Phase 2 focused on making the tools more useful and fixing issues discovered through live testing:

- Expanded the patient summary tool from 6 parallel data calls to 10, adding the clinical problem list, insurance payers, recent activity log, and upcoming appointments so a full patient profile could be retrieved in a single request
- Added search filters to the patient search tool: date of birth, modification date, program, active status, and SMS opt-in status
- Added a clinical problem list tool that returns goals, objectives, interventions, responsible staff, and target dates per problem
- Fixed four bugs identified through live API testing: treatment plan fields were returning empty due to incorrect response path parsing; activity log note content was not being retrieved due to a wrong field name; form data fields were empty due to incorrect nested parsing; and relationship records were returning a null ID due to a missing data wrapper in the response

---

## Infrastructure Summary

| Component | Detail |
|---|---|
| Cloud provider | AWS (us-east-2) |
| Instance | EC2 t3.small, Ubuntu 24.04 LTS |
| Elastic IP | 3.146.215.229 (permanent) |
| Domain | 3.146.215.229.nip.io |
| SSL | Let's Encrypt, auto-renews via certbot |
| Reverse proxy | Nginx (SSL termination, forwards to port 8000) |
| Process manager | systemd (service: bestnotes-mcp) |
| Secret storage | AWS Secrets Manager (secret: bestnotes/api-keys) |
| Log monitoring | AWS CloudWatch Logs (group: bestnotes-mcp) |
| Authentication | OAuth 2.0 with PKCE (Claude) + HMAC-SHA256 (BestNotes) |

---

## Tools Delivered (19 Total)

| Category | Tool | Type |
|---|---|---|
| Reference | get_definitions | Read |
| Reference | get_staff_list | Read |
| Patient | search_patient | Read |
| Patient | get_patient_info | Read |
| Patient | get_patient_summary | Read |
| Clinical | get_clinical_snapshot | Read |
| Clinical | get_problem_list | Read |
| Clinical | get_treatment_plan | Read |
| Clinical | get_activity_log | Read |
| Clinical | get_portal_entries | Read |
| Notes | create_note | Write |
| Forms | get_form_data | Read |
| Forms | update_form_data | Write |
| Appointments/Billing | get_appointments | Read |
| Appointments/Billing | get_billing_history | Read |
| Appointments/Billing | get_financial_info | Read |
| Contacts | register_patient | Write |
| Contacts | link_contacts | Write |
| Academic | get_academic_records | Read |

---

## Security Posture

PHI is not written to logs at any point. BestNotes API credentials are stored in AWS Secrets Manager and never appear in the source code. All traffic between Claude and the MCP server is over HTTPS. All traffic between the MCP server and BestNotes is over HTTPS. Every BestNotes API call is signed with a fresh HMAC-SHA256 signature tied to the UTC timestamp, which expires after 60 seconds, making replayed requests invalid.


