"""
get_appointments — fetch calendar appointments by scope, date range, or patient/staff.
"""

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aggregators.utils import make_error, make_success, run_sync
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}

APPT_STATUS = {
    "0": "Un-Checked-In",
    "1": "Checked-In",
    "2": "Checked-Out",
    "3": "No Show",
    "8": "Rescheduled",
    "9": "Cancelled",
}


class GetAppointmentsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope:          Literal["today", "future", "past"] | str | None = Field(
        None,
        description="Time scope: 'today', 'future', 'past', a single date 'YYYY-MM-DD', or omit and use since.",
    )
    date_range:     dict | None = Field(
        None,
        description="Date range as {'start': 'YYYY-MM-DD', 'end': 'YYYY-MM-DD'}.",
    )
    since:          str | None  = Field(
        None,
        description="RFC 2822 date — appointments created/modified since this date. Also returns deleted appointments. Cannot combine with scope.",
    )
    cid:            int | None  = Field(None, description="Filter to a specific patient CID")
    user_id:        str | None  = Field(None, description="Filter to a specific staff userId")
    include_cancelled: bool     = Field(False, description="Include cancelled appointments (only valid with since)")
    output_format:  Literal["raw", "pretty"] = Field("pretty", description="'pretty' for readable output with labelled status")

    @model_validator(mode="after")
    def validate_scope_or_since(self):
        has_scope = self.scope is not None or self.date_range is not None
        has_since = self.since is not None
        if has_scope and has_since:
            raise ValueError("Provide scope/date_range OR since, not both.")
        if not has_scope and not has_since:
            raise ValueError("Provide either scope (e.g. 'today', 'future') or since (RFC 2822 date).")
        return self


@mcp.tool(annotations=_READ_ONLY)
async def get_appointments(
    scope: str | None = None,
    date_range: dict | None = None,
    since: str | None = None,
    cid: int | None = None,
    user_id: str | None = None,
    include_cancelled: bool = False,
    output_format: str = "pretty",
) -> dict:
    """
    Fetch calendar appointments.

    Provide either a scope or a since date:
    - scope='today'          — today's appointments
    - scope='future'         — upcoming appointments
    - scope='past'           — past appointments
    - scope='2026-05-08'     — appointments on a specific date
    - date_range={'start':'2026-01-01','end':'2026-06-30'}  — date range
    - since='Mon, 01 Jan 2026 00:00:00 UTC'  — appointments modified since date (includes deletions)

    Filter by patient with cid, or by staff member with user_id.

    Status codes are translated to labels in 'pretty' output mode:
    Un-Checked-In, Checked-In, Checked-Out, No Show, Rescheduled, Cancelled.

    Args:
        scope: 'today', 'future', 'past', 'YYYY-MM-DD', or omit to use since
        date_range: {'start': 'YYYY-MM-DD', 'end': 'YYYY-MM-DD'}
        since: RFC 2822 date for modified-since query
        cid: Filter to one patient
        user_id: Filter to one staff member
        include_cancelled: Include cancelled (only valid with since)
        output_format: 'pretty' (default) or 'raw'
    """
    from endpoints.appointments import get_appointments as _get_appointments

    try:
        params = GetAppointmentsInput(
            scope=scope, date_range=date_range, since=since,
            cid=cid, user_id=user_id,
            include_cancelled=include_cancelled,
            output_format=output_format,  # type: ignore[arg-type]
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[get_appointments] scope=%s since=%s cid=%s user=%s", scope, since, cid, user_id)

    # Build scope param
    effective_scope = params.date_range or params.scope

    # Build aspect/detail for patient or user filter
    aspect: str | None = None
    detail: str | None = None
    if params.cid is not None:
        aspect = "contact"
        detail = str(params.cid)
    elif params.user_id is not None:
        aspect = "user"
        detail = str(params.user_id)

    try:
        result = await run_sync(
            _get_appointments,
            scope=effective_scope,
            modified=params.since,
            aspect=aspect,
            detail=detail,
            output=params.output_format,
            include_cancelled=params.include_cancelled if params.since else None,
            include_standard=True,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    # Map status codes to labels in pretty mode
    appointments = []
    if isinstance(result, dict):
        data = result.get("data", result)
        appointments = data.get("appointments", []) if isinstance(data, dict) else []

    if params.output_format == "pretty":
        for appt in appointments:
            if isinstance(appt, dict) and "status" in appt:
                appt["status_label"] = APPT_STATUS.get(str(appt["status"]), str(appt["status"]))

    return make_success({"count": len(appointments), "appointments": appointments})
