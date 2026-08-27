"""
get_definitions — single tool covering all BestNotes reference/catalog endpoints.
Use the category param to select which catalog to fetch.
"""

import asyncio
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from aggregators.utils import make_success, make_error, run_sync
from tools._mcp import mcp

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


class GetDefinitionsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal[
        "note_types",
        "programs",
        "relationships",
        "payers",
        "tags",
        "forms",
        "service_codes",
        "treatment_plans",
        "academic",
    ] = Field(
        ...,
        description=(
            "Which reference catalog to fetch:\n"
            "- note_types: valid log/note types for create_note and get_activity_log filters\n"
            "- programs: program/level-of-care IDs used as programId in search_patient\n"
            "- relationships: 3-letter codes (e.g. 'MTH', 'FTH', 'EMC') used in link_contacts\n"
            "- payers: insurance payer records configured in this account\n"
            "- tags: access tags and fixed tags used in register_patient\n"
            "- forms: custom data form IDs and field schemas for get_form_data/update_form_data\n"
            "- service_codes: billing procedure codes and modifiers\n"
            "- treatment_plans: assessment/TX plan IDs and field structures for get_treatment_plan\n"
            "- academic: academic years, terms, departments, classes, and period schedules"
        ),
    )
    form_id: str | None = Field(
        None,
        description="Only used when category='forms'. Fetches definition for a single form.",
    )
    include_fee_schedules: bool = Field(
        False,
        description="Only used when category='service_codes'. Include per-service fee schedule rates.",
    )


@mcp.tool(annotations=_READ_ONLY)
async def get_definitions(category: str, form_id: str | None = None, include_fee_schedules: bool = False) -> dict:
    """
    Fetch a BestNotes reference catalog by category.

    Use this before other tools when you need valid IDs or codes:
    - Before link_contacts: category='relationships' to get valid relationship codes
    - Before create_note: category='note_types' to get valid document type strings
    - Before get_form_data: category='forms' to see available form IDs and field labels
    - Before get_treatment_plan: category='treatment_plans' to see plan IDs
    - Before search_patient with programId: category='programs'
    - Before get_academic_records: category='academic' to get valid years and terms

    Returns the raw catalog data from BestNotes. Structure varies by category.
    """
    try:
        params = GetDefinitionsInput(
            category=category,  # type: ignore[arg-type]
            form_id=form_id,
            include_fee_schedules=include_fee_schedules,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    cat = params.category

    if cat == "note_types":
        from endpoints.log_type_definition import get_log_type_definition
        result, err = await asyncio.get_event_loop().run_in_executor(None, lambda: _call(get_log_type_definition))
    elif cat == "programs":
        from endpoints.program_definition import get_program_definition
        result, err = await asyncio.get_event_loop().run_in_executor(None, lambda: _call(get_program_definition))
    elif cat == "relationships":
        from endpoints.relationship_definition import get_relationship_definition
        result, err = await asyncio.get_event_loop().run_in_executor(None, lambda: _call(get_relationship_definition))
    elif cat == "payers":
        from endpoints.payer_definition import get_payer_definition
        result, err = await asyncio.get_event_loop().run_in_executor(None, lambda: _call(get_payer_definition))
    elif cat == "tags":
        from endpoints.tag_definition import get_tag_definition
        result, err = await asyncio.get_event_loop().run_in_executor(None, lambda: _call(get_tag_definition))
    elif cat == "forms":
        from endpoints.data_form_definition import get_data_form_definition
        result, err = await asyncio.get_event_loop().run_in_executor(
            None, lambda: _call(get_data_form_definition, form_id=params.form_id)
        )
    elif cat == "service_codes":
        from endpoints.service_definitions import get_service_definitions
        result, err = await asyncio.get_event_loop().run_in_executor(
            None, lambda: _call(get_service_definitions, include_fee_schedules=params.include_fee_schedules)
        )
    elif cat == "treatment_plans":
        from endpoints.asmt_tx_plan_definition import get_asmt_tx_plan_definition
        result, err = await asyncio.get_event_loop().run_in_executor(None, lambda: _call(get_asmt_tx_plan_definition))
    elif cat == "academic":
        from endpoints.academic_definition import get_academic_definition
        from endpoints.academic_periods import get_academic_period_definition
        defs_result, periods_result = await asyncio.gather(
            run_sync(get_academic_definition),
            run_sync(get_academic_period_definition),
        )
        return make_success({"sections": defs_result, "periods": periods_result})
    else:
        return make_error(f"Unknown category: {cat}", "INVALID_INPUT")

    if err:
        return make_error(err)
    return make_success(result)


def _call(fn, **kwargs):
    """Helper: call endpoint fn and return (result, error_str) tuple."""
    try:
        return fn(**kwargs), None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
