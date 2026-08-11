"""
Patient tools:
- search_patient       — find patient by name/DOB/CID (name→CID resolution)
- get_patient_info     — demographics by known CID
- get_patient_summary  — (M4) full profile in one call (6 endpoints, parallel)
- register_patient     — create a new contact record
- link_contacts        — create relationship between two existing contacts
"""

import logging
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aggregators.patient import build_patient_summary
from aggregators.utils import extract_contacts, make_error, make_success, run_sync
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY  = {"readOnlyHint": True,  "destructiveHint": False}
_READ_WRITE = {"readOnlyHint": False, "destructiveHint": False}


# ─── search_patient ───────────────────────────────────────────────────────────

class SearchPatientInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    first_name:              str | None        = Field(None, description="Patient first name")
    last_name:               str | None        = Field(None, description="Patient last name")
    dob:                     str | None        = Field(None, description="Date of birth YYYY-MM-DD")
    cid_list:                list[int] | None  = Field(None, description="Look up by known CID(s)")
    modified:                str | None        = Field(None, description="RFC 2822 datetime — return contacts modified since this time")
    modified_between:        list[str] | None  = Field(None, description="Two RFC 2822 datetimes [start, end] — return contacts modified in range")
    active:                  bool | None       = Field(None, description="Filter by active status")
    program_id:              str | None        = Field(None, description="Filter by program ID (use get_definitions category='programs')")
    include_level_of_care:   bool              = Field(False, description="Include program/LOC enrollment")
    include_related:         bool              = Field(False, description="Include linked contacts")
    include_sms_opt_in_status: bool            = Field(False, description="Include SMS opt-in status for each contact")

    @model_validator(mode="after")
    def at_least_one_filter(self):
        if not any([self.first_name, self.last_name, self.dob, self.cid_list,
                    self.modified, self.modified_between]):
            raise ValueError(
                "Provide at least one of: first_name, last_name, dob, cid_list, "
                "modified, or modified_between."
            )
        if self.modified and self.modified_between:
            raise ValueError("Provide modified OR modified_between, not both.")
        if self.modified_between and len(self.modified_between) != 2:
            raise ValueError("modified_between must contain exactly two RFC 2822 datetime strings.")
        return self


@mcp.tool(annotations=_READ_ONLY)
async def search_patient(
    first_name: str | None = None,
    last_name: str | None = None,
    dob: str | None = None,
    cid_list: list[int] | None = None,
    modified: str | None = None,
    modified_between: list[str] | None = None,
    active: bool | None = None,
    program_id: str | None = None,
    include_level_of_care: bool = False,
    include_related: bool = False,
    include_sms_opt_in_status: bool = False,
) -> dict:
    """
    Search for patients by name, date of birth, CID, or modification date.

    This is the entry point for any name-based workflow. Always call this first
    when you have a patient name but not a CID. Returns the matched contacts
    including their CID, which all other patient tools require.

    If multiple patients match, returns all candidates with a 'multiple_matches'
    flag — ask the user to clarify which patient they mean before proceeding.

    modified and modified_between accept RFC 2822 datetime strings. Use these
    to fetch contacts changed since a given time or within a date range.

    Examples:
    - search_patient(first_name="Jane", last_name="Smith")
    - search_patient(first_name="John")
    - search_patient(cid_list=[479, 480])
    - search_patient(dob="1985-03-22")
    - search_patient(modified="Mon, 01 Jan 2024 00:00:00 UTC")
    - search_patient(modified_between=["Mon, 01 Jan 2024 00:00:00 UTC", "Fri, 31 Jan 2025 00:00:00 UTC"])
    """
    from endpoints.contact import get_contact

    try:
        params = SearchPatientInput(
            first_name=first_name, last_name=last_name, dob=dob, cid_list=cid_list,
            modified=modified, modified_between=modified_between,
            active=active, program_id=program_id,
            include_level_of_care=include_level_of_care, include_related=include_related,
            include_sms_opt_in_status=include_sms_opt_in_status,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[search_patient] name=%s %s dob=%s cids=%s modified=%s", first_name, last_name, dob, cid_list, modified)

    try:
        raw = await run_sync(
            get_contact,
            cid_list=params.cid_list,
            modified=params.modified,
            modified_between=params.modified_between,
            first_name=params.first_name,
            last_name=params.last_name,
            dob=params.dob,
            active=params.active,
            program_id=params.program_id,
            get_level_of_care=params.include_level_of_care,
            get_related=params.include_related,
            get_sms_opt_in_status=params.include_sms_opt_in_status,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    contacts = extract_contacts(raw)

    if not contacts:
        return make_error(
            "No patients found matching the search criteria.",
            "PATIENT_NOT_FOUND",
        )

    count = len(contacts)
    return make_success({
        "count":            count,
        "multiple_matches": count > 1,
        "contacts":         contacts,
    })


# ─── get_patient_info ─────────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_patient_info(
    cid: int,
    include_level_of_care: bool = True,
    include_related: bool = False,
) -> dict:
    """
    Fetch demographic information for a patient by their CID.

    Use search_patient first if you only have a name.
    Returns contact details: name, DOB, gender, address, phone, email,
    program/level-of-care enrollment, and optionally linked contacts.

    Args:
        cid: Patient contact ID number
        include_level_of_care: Include program enrollment history (default True)
        include_related: Include linked contacts such as family, staff, referrals
    """
    from endpoints.contact import get_contact

    log.info("[get_patient_info] cid=%s", cid)

    try:
        raw = await run_sync(
            get_contact,
            cid_list=[cid],
            get_level_of_care=include_level_of_care,
            get_related=include_related,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    contacts = extract_contacts(raw)
    if not contacts:
        return make_error(f"Patient with CID {cid} not found.", "PATIENT_NOT_FOUND")

    return make_success(contacts[0])


# ─── get_patient_summary ─────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_patient_summary(
    cid: int,
    activity_lookback_days: int = 90,
    include_problem_details: bool = True,
    include_inactive_payers: bool = False,
) -> dict:
    """
    Comprehensive single-call patient profile.

    Runs 10 parallel sub-calls: demographics, diagnoses, medications, allergies,
    vitals, account balance, problem list, insurance payers, recent activity log,
    and upcoming appointments.

    Use this when asked to:
    - "Pull up patient [name/CID]"
    - "Show me patient history"
    - "Give me a summary of patient [name]"
    - "What do we know about this patient?"

    Returns partial results with a warnings[] list if any individual sub-call fails.

    Args:
        cid: Patient contact ID number
        activity_lookback_days: How many days back to fetch the activity log (default 90)
        include_problem_details: Include goals, objectives, and interventions per problem (default True)
        include_inactive_payers: Include inactive/terminated insurance payers (default False)
    """
    log.info("[get_patient_summary] cid=%s lookback=%d", cid, activity_lookback_days)
    return await build_patient_summary(
        cid,
        activity_lookback_days=activity_lookback_days,
        include_problem_details=include_problem_details,
        include_inactive_payers=include_inactive_payers,
    )


# ─── register_patient ─────────────────────────────────────────────────────────

class RegisterPatientInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    contact_type:    Literal["client", "regular", "business"]
    initial_contact: str       = Field(default_factory=lambda: date.today().strftime("%Y-%m-%d"), description="Date of first contact YYYY-MM-DD")
    first_name:      str | None = None
    last_name:       str | None = None
    middle_name:     str | None = None
    company:         str | None = None
    dob:             str | None = Field(None, description="Date of birth YYYY-MM-DD")
    gender:          Literal["M", "F"] | None = None
    doa:             str | None = Field(None, description="Date of admission YYYY-MM-DD")
    edoa:            str | None = Field(None, description="Estimated date of admission YYYY-MM-DD")
    dod:             str | None = Field(None, description="Date of discharge YYYY-MM-DD")
    email1:          str | None = None
    phone1:          str | None = None
    address1a:       str | None = None
    city1:           str | None = None
    state1:          str | None = None
    zip1:            str | None = None
    preferred_language: str | None = None
    preferred_pronouns: str | None = None
    gender_identity:    str | None = None
    tags:               list[str] | None = None


@mcp.tool(annotations=_READ_WRITE)
async def register_patient(
    contact_type: str,
    initial_contact: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    middle_name: str | None = None,
    company: str | None = None,
    dob: str | None = None,
    gender: str | None = None,
    doa: str | None = None,
    edoa: str | None = None,
    dod: str | None = None,
    email1: str | None = None,
    phone1: str | None = None,
    address1a: str | None = None,
    city1: str | None = None,
    state1: str | None = None,
    zip1: str | None = None,
    preferred_language: str | None = None,
    preferred_pronouns: str | None = None,
    gender_identity: str | None = None,
    tags: list[str] | None = None,
) -> dict:
    """
    Create a NEW contact record in BestNotes.

    IMPORTANT: This creates a brand-new record. Do NOT use to update an existing patient.
    BestNotes will reject duplicate registrations if firstName+lastName+gender+dob match
    a contact created in the last hour.

    contact_type must be one of:
    - 'client'   — a patient/client (requires first_name + last_name)
    - 'regular'  — a non-patient contact such as family or referral (requires first_name + last_name)
    - 'business' — an organization (requires company)

    Returns: { cid: "1234" } — the new contact's CID.
    """
    from endpoints.put_contact import put_contact

    try:
        params = RegisterPatientInput(
            contact_type=contact_type,  # type: ignore[arg-type]
            **({"initial_contact": initial_contact} if initial_contact else {}),
            first_name=first_name, last_name=last_name, middle_name=middle_name,
            company=company, dob=dob, gender=gender,  # type: ignore[arg-type]
            doa=doa, edoa=edoa, dod=dod,
            email1=email1, phone1=phone1,
            address1a=address1a, city1=city1, state1=state1, zip1=zip1,
            preferred_language=preferred_language, preferred_pronouns=preferred_pronouns,
            gender_identity=gender_identity, tags=tags,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[register_patient] type=%s name=%s %s", contact_type, first_name, last_name)

    try:
        result = await run_sync(
            put_contact,
            contact_type=params.contact_type,
            initial_contact=params.initial_contact,
            first_name=params.first_name, last_name=params.last_name,
            middle_name=params.middle_name, company=params.company,
            dob=params.dob, gender=params.gender,
            doa=params.doa, edoa=params.edoa, dod=params.dod,
            email1=params.email1, phone1=params.phone1,
            address1a=params.address1a, city1=params.city1,
            state1=params.state1, zip1=params.zip1,
            preferred_language=params.preferred_language,
            preferred_pronouns=params.preferred_pronouns,
            gender_identity=params.gender_identity,
            tags=params.tags,
        )
    except ValueError as e:
        return make_error(str(e), "INVALID_INPUT")
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    cid = result.get("data", {}).get("cid") if isinstance(result, dict) else None
    return make_success({"cid": cid, "message": "Contact created successfully."})


# ─── link_contacts ────────────────────────────────────────────────────────────

class LinkContactsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_cid:              int
    related_cid:              int
    relationship_type:        Literal["twoWay", "oneWay"] = "twoWay"
    relationship_code:        str | None = Field(None, description="3-letter code from get_definitions(category='relationships')")
    relationship_other_name:  str | None = Field(None, description="Required when relationship_code is 'OTH'. Max 36 chars.")
    emergency_contact:        bool = False
    parent_guardian:          bool = False
    legal_custody:            bool = False
    guarantor:                bool = False
    subscriber:               bool = False
    information_release:      bool = False
    web_portal:               bool = False
    next_of_kin:              bool = False


@mcp.tool(annotations=_READ_WRITE)
async def link_contacts(
    primary_cid: int,
    related_cid: int,
    relationship_type: str = "twoWay",
    relationship_code: str | None = None,
    relationship_other_name: str | None = None,
    emergency_contact: bool = False,
    parent_guardian: bool = False,
    legal_custody: bool = False,
    guarantor: bool = False,
    subscriber: bool = False,
    information_release: bool = False,
    web_portal: bool = False,
    next_of_kin: bool = False,
) -> dict:
    """
    Create a relationship between two existing BestNotes contacts.

    Use get_definitions(category='relationships') to see all valid relationship codes
    (e.g. 'MTH' = Mother, 'FTH' = Father, 'EMC' = Emergency Contact, 'OTH' = Other).

    relationship_type:
    - 'twoWay' (default) — both contacts see the relationship
    - 'oneWay' — only the primary contact's record shows the link

    When relationship_code is 'OTH', relationship_other_name is required (max 36 chars).

    Returns: { id: "6787" } — the ID of the created relationship.
    """
    from endpoints.put_contact_relationship import put_contact_relationship

    try:
        params = LinkContactsInput(
            primary_cid=primary_cid, related_cid=related_cid,
            relationship_type=relationship_type,  # type: ignore[arg-type]
            relationship_code=relationship_code,
            relationship_other_name=relationship_other_name,
            emergency_contact=emergency_contact,
            parent_guardian=parent_guardian, legal_custody=legal_custody,
            guarantor=guarantor, subscriber=subscriber,
            information_release=information_release,
            web_portal=web_portal, next_of_kin=next_of_kin,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[link_contacts] primary=%s related=%s code=%s", primary_cid, related_cid, relationship_code)

    try:
        result = await run_sync(
            put_contact_relationship,
            primary_cid=params.primary_cid,
            related_cid=params.related_cid,
            relationship_type=params.relationship_type,
            relationship_code=params.relationship_code,
            relationship_other_name=params.relationship_other_name,
            emergency_contact=params.emergency_contact,
            parent_guardian=params.parent_guardian,
            legal_custody=params.legal_custody,
            guarantor=params.guarantor,
            subscriber=params.subscriber,
            information_release=params.information_release,
            web_portal=params.web_portal,
            next_of_kin=params.next_of_kin,
        )
    except ValueError as e:
        return make_error(str(e), "INVALID_INPUT")
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    rel_id = result.get("data", {}).get("id") if isinstance(result, dict) else None
    return make_success({"relationship_id": rel_id, "message": "Relationship created successfully."})
