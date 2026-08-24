"""
Forms tools:
- get_form_data     — fetch custom data form values with field labels mapped in
- update_form_data  — set custom data form field values for a patient
"""

import logging

from pydantic import BaseModel, ConfigDict, Field

from aggregators.utils import make_error, make_success, run_sync, safe_gather
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY  = {"readOnlyHint": True,  "destructiveHint": False}
_READ_WRITE = {"readOnlyHint": False, "destructiveHint": False}


# ─── get_form_data ────────────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_form_data(
    cid: int,
    form_id: str | None = None,
    include_field_labels: bool = True,
) -> dict:
    """
    Fetch custom data form values for a patient.

    BestNotes supports custom data forms with configurable fields (text, checkbox,
    date, select, multi-select). This tool returns the patient's current values,
    optionally with human-readable field labels mapped in.

    Use get_definitions(category='forms') to see available form IDs and field schemas.

    With include_field_labels=True (default), fetches the form definition first
    and maps field IDs to readable labels in the output.

    Args:
        cid: Patient CID
        form_id: Specific form ID to fetch. Omit to return all forms.
        include_field_labels: Map field IDs to human-readable labels (default True)
    """
    from endpoints.data_form_definition import get_data_form_definition
    from endpoints.data_form import get_data_form

    log.info("[get_form_data] cid=%s form_id=%s labels=%s", cid, form_id, include_field_labels)

    # Fetch definition and data concurrently if labels requested
    if include_field_labels:
        def_result, data_result = await safe_gather(
            run_sync(get_data_form_definition, form_id=form_id),
            run_sync(get_data_form, cid_list=[cid], form_id=form_id),
        )
    else:
        def_result = None
        try:
            data_result = await run_sync(get_data_form, cid_list=[cid], form_id=form_id)
        except Exception as e:
            return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    warnings: list[str] = []

    # Build field label map from definition
    # Response: data.forms[].formDefinition[] (NOT forms[].fields[])
    label_map: dict[str, dict] = {}  # form_id -> {field_id -> {label, type}}
    if def_result and not isinstance(def_result, Exception):
        forms_def = []
        if isinstance(def_result, dict):
            data = def_result.get("data", def_result)
            forms_def = data.get("forms", []) if isinstance(data, dict) else []
        for form in forms_def:
            if not isinstance(form, dict):
                continue
            fid = str(form.get("formId") or form.get("id", ""))
            fields: dict[str, dict] = {}
            for field in form.get("formDefinition", []):
                if isinstance(field, dict):
                    field_id = str(field.get("fieldId") or field.get("id", ""))
                    fields[field_id] = {
                        "label": field.get("fieldLabel") or field.get("label") or field_id,
                        "type":  field.get("fieldType") or field.get("type", "text"),
                    }
            label_map[fid] = fields
    elif isinstance(def_result, Exception):
        warnings.append(f"form definition: {def_result}")

    if isinstance(data_result, Exception):
        return make_error(f"BestNotes error: {data_result}", "UPSTREAM_ERROR")

    # Map field values with labels
    forms_out = []
    raw_forms = []
    if isinstance(data_result, dict):
        data = data_result.get("data", data_result)
        raw_forms = data.get("forms", []) if isinstance(data, dict) else []

    for form in raw_forms:
        if not isinstance(form, dict):
            continue
        fid = str(form.get("formId") or "")
        field_defs = label_map.get(fid, {})
        mapped_fields = []
        # Response: forms[].contactData[].fieldValues[] (NOT forms[].fieldValues[])
        for contact_entry in form.get("contactData", []):
            if not isinstance(contact_entry, dict):
                continue
            for fv in contact_entry.get("fieldValues", []):
                if not isinstance(fv, dict):
                    continue
                field_id = str(fv.get("fieldId") or "")
                value = fv.get("fieldValue")
                field_info = field_defs.get(field_id, {})
                mapped_fields.append({
                    "field_id":    field_id,
                    "field_label": field_info.get("label", field_id),
                    "field_type":  field_info.get("type", "text"),
                    "value":       value,
                })
        forms_out.append({
            "form_id":    fid,
            "form_label": form.get("formLabel") or form.get("formName") or fid,
            "fields":     mapped_fields,
        })

    return make_success({"forms": forms_out}, warnings)


# ─── update_form_data ─────────────────────────────────────────────────────────

class FieldValueItem(BaseModel):
    field_id:    str = Field(..., description="Field ID from get_definitions(category='forms')")
    field_value: str = Field(
        ...,
        description=(
            "Value to set. Format by field type:\n"
            "- text: plain string\n"
            "- date: 'YYYY-MM-DD'\n"
            "- checkbox: '1' (checked) or '0' (unchecked)\n"
            "- select: exact option string\n"
            "- multi-select: 'Option1^Option2^' (caret-delimited with trailing caret)"
        ),
    )


class UpdateFormDataInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cid:          int                = Field(..., description="Patient CID")
    field_values: list[FieldValueItem] = Field(..., min_length=1, description="Field ID + value pairs to set")


@mcp.tool(annotations=_READ_WRITE)
async def update_form_data(cid: int, field_values: list[dict]) -> dict:
    """
    Set custom data form field values for a patient.

    Use get_definitions(category='forms') to get valid field IDs and their types.

    field_values is a list of {field_id, field_value} objects. Value format by type:
    - text:         plain string
    - date:         'YYYY-MM-DD'
    - checkbox:     '1' (checked) or '0' (unchecked)
    - select:       exact option string matching an available option
    - multi-select: 'Option1^Option2^' (options separated by carets, trailing caret required)

    Returns counts of contacts and fields processed, plus any warnings or errors
    from BestNotes for invalid values (non-fatal — other fields are still saved).

    Args:
        cid: Patient CID
        field_values: List of {field_id: str, field_value: str} dicts
    """
    from endpoints.put_contact_datafield import put_contact_datafield

    try:
        items = [FieldValueItem(**fv) for fv in field_values]
        params = UpdateFormDataInput(cid=cid, field_values=items)
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[update_form_data] cid=%s fields=%d", cid, len(params.field_values))

    contact_data = [{
        "cid": str(params.cid),
        "fieldValues": [{"fieldId": fv.field_id, "fieldValue": fv.field_value} for fv in params.field_values],
    }]

    try:
        result = await run_sync(put_contact_datafield, contact_data=contact_data)
    except ValueError as e:
        return make_error(str(e), "INVALID_INPUT")
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    return make_success(result)
