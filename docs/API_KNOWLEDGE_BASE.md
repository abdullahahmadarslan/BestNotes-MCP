# BestNotes API Knowledge Base
> Version: 1.57 | Host: `api.bestnotes.com` | Protocol: HTTPS POST only

---

## Authentication

Every request requires **3 fields** in the JSON body:

| Field | Description |
|---|---|
| `apiKey` | The PUBLIC key issued by BestNotes |
| `apiDate` | Current UTC timestamp: `Mon, 03 Jun 2019 22:02:58 UTC` |
| `apiSignature` | HMAC-SHA256 hash of `apiDate` using PRIVATE key |

**Important rules:**
- `apiDate` + `apiSignature` expire after **1 minute** — regenerate for every request
- Expired signature returns: `"Invalid Request Timeframe"`
- Rate limit: **10 calls per method per second** (returns 200 with error message if exceeded)
- **Never email keys** — use a HIPAA-compliant secure method only

**Python auth example:**
```python
import hmac, hashlib, datetime

api_public_key = "your_public_key"
api_private_key = "your_private_key"

api_date = datetime.datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S UTC")
api_signature = hmac.new(
    api_private_key.encode(),
    api_date.encode(),
    hashlib.sha256
).hexdigest()
```

**Base auth payload (include in every request):**
```json
{
  "apiKey": "YOUR_PUBLIC_KEY",
  "apiDate": "Mon, 03 Jun 2019 22:02:58 UTC",
  "apiSignature": "hmac_sha256_hash_here"
}
```

---

## Date Format Notes (as of Dec 28, 2022)

- `getAllergies`, `getDiagnosis`, `getMedications`, `getVitals`:
  - DateTime: ISO 8601 → `YYYY-MM-DDTHH:MM:SS-0600`
  - Date only: `YYYYMMDD`
- All other methods: older format (not changed to avoid breaking existing integrations)

---

## API Endpoints Reference

### Parameter Key
- `*` = required
- `**` = at least one of these required
- `***` = must be used with another parameter

---

## 1. Get Contact
**URL:** `POST https://api.bestnotes.com/api/v1/get/contact`

**Purpose:** Returns contact/patient demographic data.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `apiKey` | * | |
| `apiDate` | * | |
| `apiSignature` | * | |
| `cidList` | ** | Array of contact IDs |
| `modified` | ** | RFC 2822 date — returns contacts modified since |
| `modifiedBetween` | ** | Array of 2 RFC 2822 dates |
| `firstName` | ** | Exact match |
| `lastName` | ** | Exact match |
| `dob` | ** | Exact match |
| `active` | *** | Boolean — must pair with another param |
| `programId` | *** | Exact program ID — must pair with another param |
| `getRelated` | optional | Boolean — returns related contacts |
| `getLevelOfCare` | optional | Boolean — returns level of care / programs |
| `getSmsOptInStatus` | optional | Boolean — returns SMS opt-in data |

**Key Fields Returned:**
```
cid, altid, globalId, type, firstName, middleName, lastName, nickName,
dob, gender, ethnic, race, preferredLanguage, preferredPronouns, genderIdentity,
address, email, phone, ssn, maritalStatus, facilityName,
active, inactiveReason, qualified,
initialContact, doa (date of admission), dod (date of discharge),
provider1-4 (with names and titles),
tags, referralCategory, importId
```

**Optional Extended Data:**
- `getLevelOfCare: true` → adds `levelOfCare[]` array with program name, location, dates, staffAssigned
- `getRelated: true` → adds `relatedContacts[]` array
- `getSmsOptInStatus: true` → adds `smsOptInStatus` object (status: Not Opted In | pending | opted_in | opted_out)

**Sample Request:**
```json
{ "cidList": [123, 789, 456] }
```

---

## 2. Get Data Form Definition
**URL:** `POST https://api.bestnotes.com/api/v1/get/dataFormDefinition`

**Purpose:** Returns form schema — field labels and IDs. Use this to understand what fields exist before pulling data.

**Parameters:** `formId` (optional — omit to get all forms)

**Returns:** Array of forms, each with `formId`, `formLabel`, and `formDefinition[]` containing `fieldId`, `fieldType`, `fieldLabel`, `fieldOrder`

**Use case:** Call this first to map fieldIds before calling `getDataForm`.

---

## 3. Get Data Form
**URL:** `POST https://api.bestnotes.com/api/v1/get/dataForm`

**Purpose:** Returns actual form data values for contacts.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `formId` | optional | Specific form to retrieve |
| `cidList` | ** | Array of contact IDs |
| `modified` | ** | RFC 2822 date |

**Returns:** For each form → array of contacts → array of `fieldId` + `fieldValue` pairs. Also includes `sessionId` for incident report entries.

---

## 4. Get Ledger Balance
**URL:** `POST https://api.bestnotes.com/api/v1/get/ledgerBalance`

**Purpose:** Returns current ledger balance for a single client.

**Parameters:** `cid*` (single CID only)

**Returns:**
```json
{ "cid": "2113", "balance": "2498.88" }
```
- Positive = client owes
- Negative = owed to client

---

## 5. Get Log Type Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/logTypeDefinition`

**Purpose:** Returns all activity log types (note types). Required before calling `getLogFeed` to know valid `noteTypes`.

**Returns:** Array of `{ logType, logTitle }`. Group notes have prefix `GN_` and include `associatedGroups[]`.

**Use case:** Always call this first to discover available log types for the account.

---

## 6. Get Log Feed
**URL:** `POST https://api.bestnotes.com/api/v1/get/logFeed`

**Purpose:** Returns summary list of activity log entries (not full content).

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `modified` | ** | RFC 2822 UTC date — cannot use with `modifiedBetween` |
| `modifiedBetween` | ** | Array of 2 RFC 2822 UTC dates — cannot use with `modified` |
| `noteTypes` | optional | Array of strings (use logTypes from `getLogTypeDefinition`) |
| `cid` | optional | Single contact ID |

**Date fields explained:**
- `logDate` — date of last edit (or created date if never edited)
- `activityLogDate` — date of service as shown in BestNotes
- `created` — document creation date
- `lastModified` — last update (all zeros if never modified)
- `status` — Unlocked | Locked | Audited

**Returns:** Array of log summaries with `logId`, `title`, `noteType`, `status`, `cidList`, `userSigners[]`, `contactSigners[]`

---

## 7. Get Log Entry
**URL:** `POST https://api.bestnotes.com/api/v1/get/logEntry`

**Purpose:** Returns full content of a specific log entry.

**Parameters:** `logId*`, `created` (optional), `modified` (optional)

**Returns:** Full log with `content` (HTML), `documentType`, `status`, `userSigners[]`, `contactSigners[]`

**Special case — `GN_INCIDENT` type:** Returns additional `contactData[]` array with discrete field values:
- `cid: "0"` = group-wide data points
- `cid: "1841"` etc. = per-patient data points

---

## 8. Get Patient Portal Notes
**URL:** `POST https://api.bestnotes.com/api/v1/get/portalEntries`

**Purpose:** Returns notes shared to a patient's portal for a specific related contact.

**Parameters:**
- `clientCID` or `clientALTID` (one required, not both)
- `relatedCID`, `relatedALTID`, or `relatedEMAIL` (exactly one required)

**Returns:** Array of log summaries visible to that related contact.

---

## 9. Put File
**URL:** `POST https://api.bestnotes.com/api/v1/put/file`

**Purpose:** Upload a file to a patient's chart.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `cid` | * | Target patient |
| `data` | * | File content — base64 encoded |
| `type` | * | MIME type (e.g., `application/pdf`, `image/png`) |
| `name` | * | File name |
| `reviewerList` | optional | Array of userids — PDF only |

**Limits:** Max file size 50MB. `reviewerList` only works for PDFs.

---

## 10. Get Academic Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/eduDefinition`

**Purpose:** Returns academic year, departments, classes, sections.

**Returns:** Array of sections with `sectionID`, `ayear`, `department`, `class`, `teacher`, `period`, `seats`, `location`

---

## 11. Get Academic Period Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/eduPeriods`

**Purpose:** Returns class period schedules.

**Returns:** Array of `{ periodID, period, periodStart, periodEnd }`

---

## 12. Get Academic Enrollment
**URL:** `POST https://api.bestnotes.com/api/v1/get/eduEnrollment`

**Purpose:** Returns student enrollment in academic classes.

**Parameters:** `cidList*`, `ayear*`, `aterm*`

**Returns:** Per student: `sectionID`, term info, grades, dates

---

## 13. Get Academic Assignments
**URL:** `POST https://api.bestnotes.com/api/v1/get/eduAssignments`

**Purpose:** Returns assignment scores and grades.

**Parameters:** `cidList*`, `ayear*`, `aterm` (optional)

**Returns:** Per student: `assignment`, `score`, `points`, `grade`, `type`, `assigndate`

---

## 14. Get Asmt & Tx Plan Definition
**URL:** `POST https://api.bestnotes.com/api/v1/get/asmtTxPlanDefinition`

**Purpose:** Returns the schema/structure of all assessment and treatment planning tabs.

**Returns:** Array of plans with `planid`, `planLabel`, `planVersion`, and `planDetails[]` (sections, fields, types, defaults, table config)

**Use case:** Call this first to get `planId` values and field structures before calling `getAsmtTxPlan`.

---

## 15. Get Asmt & Tx Plan
**URL:** `POST https://api.bestnotes.com/api/v1/get/asmtTxPlan`

**Purpose:** Returns a patient's actual assessment/treatment plan data.

**Parameters:** `cidList*`, `planId*` (from `getAsmtTxPlanDefinition`)

**Returns:** Per patient: `planVersion`, `planDetails[]` with `fieldid`, `fieldValue`, `x_id`, `y_id` (table coordinates)

---

## 16. Get Allergies
**URL:** `POST https://api.bestnotes.com/api/v1/get/allergies`

**Purpose:** Returns allergy list for a single client.

**Parameters:** `cid*` (single only), `modified` (optional RFC 2822 date)

**Returns:** Array of allergies with: `allergyName`, `status`, `type`, `reaction`, `severity`, `onSetDate`, `rxNorm`, `source`

---

## 17. Get Diagnosis
**URL:** `POST https://api.bestnotes.com/api/v1/get/diagnosis`

**Purpose:** Returns current diagnosis list.

**Parameters:** `cidList*` (array)

**Returns:** Per CID: array of diagnoses with `icd10code`, `description`, `codeSystem` (DSM5 / ICD10), `onsetDate`, `status`

---

## 18. Get Medications
**URL:** `POST https://api.bestnotes.com/api/v1/get/medications`

**Purpose:** Returns medication list for a single client.

**Parameters:** `cid*` (single only), `modified` (optional)

**Returns:** Array of medications with: `medName`, `status`, `dosage`, `form`, `route`, `frequency`, `startDate`, `endDate`, `rxNorm`, `provider`, `source`, `changeLog`

- `type: "R"` = prescribed, `type: "O"` = over-the-counter

---

## 19. Get Payer Definition
**URL:** `POST https://api.bestnotes.com/api/v1/get/payerDefinition`

**Purpose:** Returns all payers (active and inactive) configured in the account.

**Returns:** Array of payers with `payerId`, `payerName`, `hcfaPayerId`, `ubPayerId`, `address`, `phone`, `tradingPartnerNumber`, `active`

---

## 20. Get Payers
**URL:** `POST https://api.bestnotes.com/api/v1/get/payers`

**Purpose:** Returns payers assigned to a specific client, with optional authorization data.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `cid` | ** | Single CID |
| `cidList` | ** | Array of CIDs |
| `includeAuths` | optional | Boolean — includes authorization records |
| `includeInactive` | optional | Boolean — includes inactive payers |

**Returns:** Per client: payer name, priority, subscriber info, group info. If `includeAuths: true` → `authorizations[]` with auth number, units available/used, dates, codes.

---

## 21. Get Problem List
**URL:** `POST https://api.bestnotes.com/api/v1/get/problemList`

**Purpose:** Returns clinical problem list for a single client.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `cid` | * | Single CID only |
| `includeInactive` | optional | Boolean — show inactive problems |
| `includeDetails` | optional | Boolean — include goals, objectives, interventions |

**Returns:** Array of problems with `dxtxId`, `diagnosisId`, `discipline`, `dimension`, `problem`, `createdon`, `status`, `targetDate`, `completionDate`

**If `includeDetails: true`** → each problem also returns `problemDetails`:
- `description`, `evidence`
- `objectiveDetails[]` — objective text, interventions, responsible party, dates, `goalsAssociated[]`
- `goalDetails[]` — goal text with `goalId` and `orden`

---

## 22. Get Program Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/programDefinition`

**Purpose:** Returns all program/level-of-care definitions. Use `id` values to filter `getContact` by `programId`.

**Returns:**
```json
{ "programs": [{ "id": "3", "program": "Hospitalization" }, { "id": "7", "program": "Outpatient" }] }
```

---

## 23. Get Relationship Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/relationshipDefinition`

**Purpose:** Returns all relationship type codes — used when creating contact relationships via `putContactRelationship`.

**Returns:** Array of `{ code, name }` e.g. `{ "code": "MTH", "name": "Mother" }`, `{ "code": "EMC", "name": "Emergency contact" }`

**Use case:** Get codes from here, then pass them into `putContactRelationship` as `relationshipCode`.

---

## 24. Get Service Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/servicesDefinitions`

**Purpose:** Returns billing service codes, modifiers, fee schedules for the company.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `accountId` | optional | Filter to a single billing account |
| `includeFeeSchedules` | optional | Boolean — include fee schedule rates per service |

**Returns:**
- `feeScheduleDetails[]` — list of fee schedules with `feeScheduleId`, `feeScheduleTitle`, `feeScheduleActive`
- `codeModifiers[]` — modifier codes with `modifierId`, `modifier`
- `servicesDefinitions[]` — per account: `accountDetails` + `services[]` with `officeCode`, `procedureCode`, `description`, `billRate`, `payRate`, `inactive`, `modifiers[]`, `feeScheduleRates[]`

---

## 25. Get Service Details
**URL:** `POST https://api.bestnotes.com/api/v1/get/services`

**Purpose:** Returns billed service transaction records for a client.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `cid` | * | Single CID only |
| `accountId` | optional | Filter by billing account |
| `created` | optional | RFC 2822 date |
| `createdBetween` | optional | Array of 2 RFC 2822 dates |
| `modified` | optional | RFC 2822 date |
| `modifiedBetween` | optional | Array of 2 RFC 2822 dates |

**Note:** Only one date filter per request.

**Returns:** Array of service entries with `entryId`, `transactionDate`, `billCode`, `charge`, `deposit`, `refund`, `discount`, `units`, `unitAmount`, `providerId`, `providerName`, `modifier1-4`, `authorizationId`, `createdOn`, `modifiedOn`

---

## 26. Get Tag Definitions
**URL:** `POST https://api.bestnotes.com/api/v1/get/tagDefinition`

**Purpose:** Returns all tag definitions — access tags, fixed tags, and user tags. Use tag values when creating contacts via `putContact`.

**Returns:**
- `accessTags[]` — system access tags (`LOC_` prefix, e.g. `LOC_Global`, `LOC_Current`)
- `fixedTags[]` — fixed company tags assignable on contact creation
- `userTags[]` — user-created tags

**Note:** `LOC_` prefix on access tags can be included or omitted — validated either way.

---

## 27. Get Users
**URL:** `POST https://api.bestnotes.com/api/v1/get/users`

**Purpose:** Returns staff/user accounts for the BestNotes instance.

**Parameters:** `active` (optional Boolean — filter active/inactive users)

**Returns:** Array of users with `userId`, `userFullName`, `userCreationDate`, `userEmailAddress`, `userEmailAddressVerified`, `userMFAEnabled`, `userType` (Administrator / Regular), `userActiveInSystem`, `userTimeZone`, `userPermissionGroup`

**Use case:** Get `userId` values needed for `putDocumentation` (userId, signerList).

---

## 28. Get Vitals
**URL:** `POST https://api.bestnotes.com/api/v1/get/vitals`

**Purpose:** Returns vital sign entries for a single client. Dates use ISO 8601 format as of Dec 2022.

**Parameters:** `cid*` (single CID only)

**Returns:** Array of vitals with:
- Height/weight: `heightInFeet`, `heightInInch`, `weight`, `bmi`, `dbw`, `ibw`
- Blood pressure (standing/sitting/lying): `bpStandingSys/Dia`, `bpSittingSys/Dia`, `bpLyingSys/Dia`
- Pulse (standing/sitting/lying): `pulseStanding`, `pulseSitting`, `pulseLying`
- Other: `temperature`, `oxygen`, `respiration`, `notes`, `dateRecorded`

---

## 29. Get Appointments
**URL:** `POST https://api.bestnotes.com/api/v1/get/appointments`

**Purpose:** Returns calendar appointments linked to contacts. Appointments without a type or without a contact attached are not returned (unless using `modified`).

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `scope` | ** | `"today"`, `"future"`, `"past"`, single date `"2021-05-20"`, or range `{"start":"...","end":"..."}` |
| `modified` | ** | Single RFC-2822 datetime — returns appointments created/modified since; also returns deleted appointments |
| `aspect` | optional | `"user"` or `"contact"` — required if `detail` is used |
| `detail` | optional | userId if aspect=user; CID if aspect=contact |
| `output` | optional | `"raw"` (default) or `"pretty"` |
| `apptType` | optional | Numeric array of appointment type IDs to filter |
| `includeCancelled` | *** | Boolean — use with `modified` only |
| `includeStandard` | *** | Boolean — use with `modified` only |

**Status field values:** `0`=Un-Checked-In, `1`=Checked-In, `2`=Checked-Out, `3`=No Show, `8`=Rescheduled, `9`=Cancelled

**Raw output fields:** `entryId`, `owner`, `scheduledBy`, `series` (recurring if set), `title`, `logid`, `startTime` (epoch), `endTime` (epoch), `apptTypeId`, `apptType`, `status`, `primaryContact`, `invitedUsers[]`, `invitedContacts[]`, `deletedAppointments[]` (only when `modified` used)

**Pretty output fields:** `apptId`, `owner`, `employee`, `type`, `title`, `time`, `timezone`, `contactId`, `firstName`, `lastName`, `mobile`, `email`

---

## 30. Put Contact
**URL:** `POST https://api.bestnotes.com/api/v1/put/contact`

**Purpose:** Creates a NEW contact in BestNotes. Does NOT update existing contacts.

**Duplicate check:** Rejects if `firstName`, `middleName`, `lastName`, `gender`, and `dob` all match a contact created in the last hour.

**Parameters:** All contact fields go inside a `contact` object:

| Field | Required | Notes |
|---|---|---|
| `type` | * | `client`, `regular`, or `business` |
| `initialContact` | * | YYYY-MM-DD |
| `company` | ** | Required for `business` type |
| `firstName` + `lastName` | ** | Required for `client` or `regular` type (36 char max each) |
| `accessTags` | required | Array — defaults to `["Global"]`. Use `getTagDefinition` for options |
| `tags` | optional | Array — fixed tags only |
| `dob` | optional | YYYY-MM-DD |
| `doa`, `edoa`, `dod`, `edod` | optional | YYYY-MM-DD |
| `gender` | optional | `"M"` or `"F"` |
| `active` | optional | `1` or `0` — defaults to `1` |
| `phone1-4` | optional | 7–15 characters |
| `email1`, `email2` | optional | Validated for format |

**Returns:** `{ "cid": "1234" }` — the new contact's CID.

---

## 31. Put Contact Datafield
**URL:** `POST https://api.bestnotes.com/api/v1/put/datafield`

**Purpose:** Add or update Data Form field values for one or more contacts. Use `getDataFormDefinition` to get field IDs first.

**Parameters:** `contactData*` — array of objects, each with `cid` and `fieldValues[]`

**Field value formats by type:**
- Text: plain string
- Multi-line text: string with newlines
- Date: `"YYYY-MM-DD"`
- Checkbox: `"1"` (checked) or `"0"` (unchecked)
- Select box: the option string value
- Multi-select: `"Option1^Option2^"` (caret-delimited, trailing caret)

**Returns:** `numberContacts`, `numberFields` processed, plus `warnings[]` and `errors[]` arrays with `cid`, `fieldId`, `fieldValue`, `messages[]`

---

## 32. Put Contact Relationship
**URL:** `POST https://api.bestnotes.com/api/v1/put/contactRelationship`

**Purpose:** Creates a relationship between two existing contacts.

**Parameters:** All inside a `relationship` object:
| Param | Required | Notes |
|---|---|---|
| `primaryCid` | * | Single CID |
| `relatedCid` | * | Single CID |
| `relationshipType` | optional | `"twoWay"` (default) or `"oneWay"` |
| `relationshipCode` | optional | 3-letter code from `getRelationshipDefinition` |
| `relationshipOtherName` | required if code=OTH | 36 char max |

**Relationship type boolean options** (set any combination inside `options` object):
`primaryReferral`, `secondaryReferral`, `referredOut`, `emergencyContact`, `parentGuardian`, `legalCustody`, `probationOfficer`, `caseManager`, `sponsor`, `informationRelease`, `guarantor`, `subscriber`, `webPortal`, `nextOfKin`

**Returns:** `{ "id": "6787" }` — ID of the created relationship.

---

## 33. Put Documentation
**URL:** `POST https://api.bestnotes.com/api/v1/put/documentation`

**Purpose:** Create a note, template, or group note on a patient's chart. All fields go inside a `document` object.

**Parameters:**
| Param | Required | Notes |
|---|---|---|
| `cid` | ** | Single patient (for individual notes/templates) |
| `cidList` | ** | Array of CIDs (for group notes) |
| `userId` | * | Assigned user — auto-added as signer |
| `documentType` | ** | Note/template ID from `getLogTypeDefinition` (e.g. `"note"`, `"T_1302622446"`, `"GN_xxxxx"`) |
| `documentGroupId` | ** | Group session ID for group notes (from `getLogTypeDefinition` associatedGroups) |
| `documentDate` | optional | CT datetime: `"2025-06-30T07:01:50"` |
| `signerList` | optional | Array of userIds to add as signers (userId is auto-added) |
| `content` | optional | Plain text for basic note types only (no HTML, not for templates/group notes) |

**Note type prefixes:**
- No prefix / basic = simple text note (supports `content` param)
- `T_` prefix = template
- `GN_` prefix = group note (use `cidList` + `documentGroupId`)
- `html_` prefix = HTML note

**Returns:**
- Individual note: `{ "logId": "20187621476863" }`
- Group note: `{ "groupSessionId": "75899" }`

---

## MCP Tool Mapping (Planned)

| MCP Tool Name | BestNotes Endpoint(s) |
|---|---|
| `get_patient_summary` | `getContact` + `getDiagnosis` + `getMedications` + `getAllergies` |
| `get_patient_chart` | `getContact` + `getLogFeed` + `getLogEntry` |
| `get_clinical_data` | `getDiagnosis` + `getMedications` + `getAllergies` + `getVitals` |
| `get_financial_info` | `getLedgerBalance` + `getPayers` |
| `get_activity_log` | `getLogFeed` + `getLogEntry` |
| `get_assessments` | `getAsmtTxPlanDefinition` + `getAsmtTxPlan` |
| `upload_document` | `putFile` |
| `create_note` | `putDocumentation` |
| `get_appointments` | `getAppointments` |
| `get_form_data` | `getDataFormDefinition` + `getDataForm` |

---

## Common Patterns & Gotchas

1. **Always regenerate auth per request** — signature expires in 1 minute
2. **Definition → Data pattern**: Many endpoints have a `*Definition` counterpart. Call definition first to get IDs (formId, planId, logType), then use those IDs to fetch actual data.
3. **CID vs cidList**: Some endpoints only accept `cid` (single string), others accept `cidList` (array). Check each endpoint carefully.
4. **Group notes (GN_)**: Identified by `GN_` prefix in `logType`. Full group data is in `contactData[]` inside `getLogEntry` with `cid: "0"` for group-level and per-patient CIDs for individual data.
5. **Whitelist IP**: After first successful API call, client must whitelist the server's IP in BestNotes Settings → APIs.
6. **PHI visibility**: Client must enable "Show Identifying PHI" in API credentials for contact PII to appear in responses.
7. **`active` param**: Cannot be used alone — must be paired with `cidList`, `modified`, `modifiedBetween`, `firstName`, `lastName`, or `dob`.
8. **putContact does NOT update** — it only creates. To update field values, use `putContactDatafield`.
9. **Date-only filter restriction in getServices**: Only one of `created`, `createdBetween`, `modified`, `modifiedBetween` per request.
10. **Appointments without type**: Standard appointments (no type) are excluded from `getAppointments` when using `scope`. Use `modified` + `includeStandard: true` to include them.
11. **putDocumentation `content` param**: Only works for basic note types (no `T_`, `GN_`, or `html_` prefix). Plain text only — no HTML.
12. **Multi-select field format in putContactDatafield**: Values separated by carets with trailing caret — e.g. `"Option1^Option2^"`

---

## Version History (v1.57)

| Version | Date | Change |
|---|---|---|
| 1.57 | 2026-04-22 | Return SMS opt-in data on `getContact` |
| 1.56 | 2026-04-20 | Return recently deleted appointments when `modified` used in `getAppointments` |
| 1.55 | 2026-04-13 | `modified` in `getAppointments` requires RFC-2822 format |
| 1.54 | 2026-04-01 | Added `apptType` param to `getAppointments` |
| 1.53 | 2026-03-23 | `getLogEntry` for group notes returns discrete `contactData[]` array |
| 1.52 | 2026-03-20 | Added `content` param to `putDocumentation` for basic note types |
| 1.51 | 2026-03-17 | Added `getTagDefinition` |
| 1.50 | 2026-03-16 | Added `modified` param to `getAppointments`; `includeCancelled` and `includeStandard` options |
| 1.49 | 2025-09-08 | Added `groupSessionId` to `getLogFeed` output for group notes |
| 1.48 | 2025-08-20 | Added `documentGroupId` and `cidList` for group notes in `putDocumentation` |
| 1.47 | 2025-08-14 | Added `associatedGroups` to group note output in `getLogTypeDefinitions` |
| 1.46 | 2025-08-07 | Added `reviewerList` param to `putFile` (PDF only) |
| 1.45 | 2025-07-09 | Added `getProgramDefinition` |
| 1.44 | 2025-07-07 | Added `programId` filter to `getContact` |
| 1.43 | 2025-07-01 | Added `putDocumentation` |
| 1.42 | 2025-06-18 | Added `cidList` param to `getPayers` |
| 1.41 | 2025-05-15 | Added `getUsers` |
| 1.40 | 2025-04-07 | Added assigned staff array to Level of Care in `getContact` |
| 1.39 | 2025-03-24 | Added `active` boolean param to `getContact` |
| 1.38 | 2025-01-16 | Added `getRelationshipDefinition` & `putContactRelationship` |
| 1.37 | 2024-12-13 | Added `facilityName` to `getContact` |
| 1.36 | 2024-11-25 | Added `getPayerDefinition` |
| 1.35 | 2024-10-14 | Added contact search params (firstName, lastName, dob) to `getContact` |
| 1.34 | 2024-10-02 | Added `preferredPronouns` & `genderIdentity` to `getContact` |
| 1.33 | 2024-08-24 | Added `modifiedBetween` param to `getContact` |
| 1.32 | 2024-05-08 | `getProblemList` now includes `diagnosisId` |
| 1.31 | 2024-04-29 | Added `maritalStatus` to `getContact` |
| 1.30 | 2024-02-28 | Added `getProblemList` |
| 1.28 | 2024-02-15 | Added `accountId` & `includeFeeSchedules` to `getServicesDefinitions` |
| 1.27 | 2023-12-12 | Added `getPayers` |
