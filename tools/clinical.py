"""
Clinical tools:
- get_clinical_snapshot  — diagnoses + medications + allergies [+ vitals], parallel
- get_problem_list       — clinical problem list with goals/objectives/interventions
- get_treatment_plan     — assessment/TX plan with field labels mapped to patient values
"""

import asyncio
import html
import logging
import re

from pydantic import BaseModel, ConfigDict, Field

from aggregators.utils import make_error, make_success, run_sync, safe_gather
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


# ─── get_clinical_snapshot ────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_clinical_snapshot(
    cid: int,
    include_vitals: bool = False,
    include_problem_list: bool = True,
    include_problem_details: bool = True,
) -> dict:
    """
    Fetch a patient's current clinical status in one call.

    Concurrently retrieves diagnoses (ICD-10 codes), current medications
    (with dosage and frequency), allergies (with severity and reaction),
    and the clinical problem list. Optionally includes vital signs.

    Use this for questions like:
    - "What are this patient's meds and allergies?"
    - "What are the current diagnoses?"
    - "Give me the clinical status for patient [CID]"

    Returns partial data with warnings[] if any individual call fails.

    Args:
        cid: Patient CID
        include_vitals: Also fetch vital signs (BP, weight, pulse, BMI, etc.)
        include_problem_list: Include the clinical problem list (default True)
        include_problem_details: Include goals, objectives, and interventions per problem (default True)
    """
    from endpoints.diagnosis import get_diagnosis
    from endpoints.medications import get_medications
    from endpoints.allergies import get_allergies
    from endpoints.vitals import get_vitals
    from endpoints.problem_list import get_problem_list

    log.info("[get_clinical_snapshot] cid=%s vitals=%s problems=%s", cid, include_vitals, include_problem_list)

    coros = [
        run_sync(get_diagnosis, cid_list=[cid]),
        run_sync(get_medications, cid=cid),
        run_sync(get_allergies, cid=cid),
    ]
    labels = ["diagnoses", "medications", "allergies"]

    if include_vitals:
        coros.append(run_sync(get_vitals, cid=cid))
        labels.append("vitals")

    if include_problem_list:
        coros.append(run_sync(get_problem_list, cid=cid, include_details=include_problem_details, include_inactive=False))
        labels.append("problem_list")

    results = await safe_gather(*coros)

    data: dict = {}
    warnings: list[str] = []
    for label, result in zip(labels, results):
        if isinstance(result, Exception):
            warnings.append(f"{label}: {type(result).__name__}: {result}")
            data[label] = None
        else:
            data[label] = result

    return make_success(data, warnings)


# ─── get_problem_list ─────────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_problem_list(
    cid: int,
    include_inactive: bool = False,
    include_details: bool = True,
) -> dict:
    """
    Fetch a patient's clinical problem list.

    With include_details=True (default), each problem includes its associated
    goals, objectives, interventions, responsible staff, and target dates.

    Use this for questions like:
    - "What's on the problem list for this patient?"
    - "Show me the goals and objectives for patient [CID]"

    Args:
        cid: Patient CID
        include_inactive: Include resolved or inactive problems
        include_details: Include goals, objectives, and interventions per problem (recommended)
    """
    from endpoints.problem_list import get_problem_list as _get_problem_list

    log.info("[get_problem_list] cid=%s details=%s inactive=%s", cid, include_details, include_inactive)

    try:
        result = await run_sync(
            _get_problem_list,
            cid=cid,
            include_inactive=include_inactive,
            include_details=include_details,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    return make_success(result)


# ─── get_treatment_plan ───────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_treatment_plan(cid: int, plan_id: str | None = None) -> dict:
    """
    Fetch a patient's assessment and treatment plan with human-readable labels.

    First fetches the plan definitions to get field labels, then fetches the
    patient's actual plan data and maps labels to values — so you get
    readable output like "Presenting Problem: ..." instead of raw fieldIds.

    Use get_definitions(category='treatment_plans') to see available plan IDs
    and their names before calling this tool.

    If plan_id is omitted, all available plans are fetched (can be slow).

    Use this for:
    - "Show me the treatment plan for patient [CID]"
    - "What does the intake assessment say?"

    Args:
        cid: Patient CID
        plan_id: Specific plan ID (e.g. 'IA' for Intake Assessment). Omit to fetch all.
    """
    from endpoints.asmt_tx_plan_definition import get_asmt_tx_plan_definition
    from endpoints.asmt_tx_plan import get_asmt_tx_plan

    log.info("[get_treatment_plan] cid=%s plan_id=%s", cid, plan_id)

    def _clean(raw: str) -> str:
        """Unescape HTML entities and strip HTML tags from field labels."""
        return re.sub(r"<[^>]+>", "", html.unescape(raw)).strip()

    # Phase 1: fetch plan definitions to build label + section maps
    try:
        definition_raw = await run_sync(get_asmt_tx_plan_definition)
    except Exception as e:
        return make_error(f"Failed to fetch plan definitions: {e}", "UPSTREAM_ERROR")

    # Response structure: data.asmtTxPlanDefinition[]
    plans_def: list = []
    if isinstance(definition_raw, dict):
        inner = definition_raw.get("data", {})
        if isinstance(inner, dict):
            plans_def = inner.get("asmtTxPlanDefinition", [])

    # label_map:   {planid -> {fieldid -> cleaned field label}}
    # section_map: {planid -> {fieldid -> section label}}
    label_map:   dict[str, dict[str, str]] = {}
    section_map: dict[str, dict[str, str]] = {}
    plan_names:  dict[str, str] = {}

    for plan in plans_def:
        if not isinstance(plan, dict):
            continue
        pid = str(plan.get("planid", ""))
        if not pid:
            continue
        plan_names[pid] = _clean(plan.get("planLabel", pid)).lstrip("*").strip()
        fld: dict[str, str] = {}
        sec: dict[str, str] = {}
        for detail in plan.get("planDetails", []):
            if not isinstance(detail, dict):
                continue
            fid = str(detail.get("fieldid", ""))
            if not fid:
                continue
            raw_label = detail.get("fieldLabel") or ""
            fld[fid] = _clean(raw_label) if raw_label else ""
            raw_sec = detail.get("sectionLabel") or ""
            sec[fid] = _clean(raw_sec) if raw_sec else ""
        label_map[pid] = fld
        section_map[pid] = sec

    # Determine which plan IDs to fetch
    target_plan_ids = [plan_id] if plan_id else list(label_map.keys())

    if not target_plan_ids:
        return make_success({"plans": []}, warnings=["No treatment plan definitions found."])

    # Phase 2: fetch patient plan data for each plan_id (concurrent)
    plan_results = await safe_gather(*[
        run_sync(get_asmt_tx_plan, cid_list=[cid], plan_id=pid)
        for pid in target_plan_ids
    ])

    output = []
    warnings: list[str] = []

    for pid, result in zip(target_plan_ids, plan_results):
        if isinstance(result, Exception):
            warnings.append(f"plan {pid}: {result}")
            continue

        # Response structure: data.asmtTxPlan.details.{cid}.planDetails[]
        patient_data: list = []
        if isinstance(result, dict):
            plan_obj = result.get("data", {}).get("asmtTxPlan", {})
            for cid_entry in plan_obj.get("details", {}).values():
                if isinstance(cid_entry, dict):
                    patient_data = cid_entry.get("planDetails", [])
                    break

        field_labels = label_map.get(pid, {})
        sec_labels   = section_map.get(pid, {})
        mapped_fields = []
        for field in patient_data:
            if not isinstance(field, dict):
                continue
            fid   = str(field.get("fieldid", ""))
            value = field.get("fieldValue")
            if value is None or value == "":
                continue
            mapped_fields.append({
                "section": sec_labels.get(fid, ""),
                "field":   field_labels.get(fid, fid),
                "value":   value,
            })

        output.append({
            "plan_id":    pid,
            "plan_label": plan_names.get(pid, pid),
            "fields":     mapped_fields,
        })

    return make_success({"plans": output}, warnings)
