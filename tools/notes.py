"""
Notes tools:
- get_activity_log  — fetch recent log/note entries for a patient (feed + content)
- create_note       — create a progress note on a patient's chart
"""

import html
import logging
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aggregators.utils import make_error, make_success, run_sync, safe_gather
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY  = {"readOnlyHint": True,  "destructiveHint": False}
_READ_WRITE = {"readOnlyHint": False, "destructiveHint": False}


# ─── get_activity_log ─────────────────────────────────────────────────────────

class GetActivityLogInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cid:          int | None       = Field(None, description="Filter to one patient CID. Omit for all patients.")
    since:        str | None       = Field(None, description="RFC 2822 date — notes modified since this date, e.g. 'Mon, 01 Jan 2025 00:00:00 UTC'. Mutually exclusive with date_range.")
    date_range:   list[str] | None = Field(None, description="Two RFC 2822 dates [start, end]. Mutually exclusive with since.")
    note_types:   list[str] | None = Field(None, description="Filter by note type strings. Use get_definitions(category='note_types') for valid values.")
    fetch_content: bool            = Field(True, description="Fetch full text content of each entry (one API call per note). Set False for a summary list only.")
    max_entries:  int              = Field(10, ge=1, le=50, description="Max entries to fetch content for. Applies only when fetch_content=True.")

    @model_validator(mode="after")
    def validate_dates(self):
        if self.since and self.date_range:
            raise ValueError("Provide since OR date_range, not both.")
        if not self.since and not self.date_range:
            raise ValueError("Either since or date_range is required.")
        return self


@mcp.tool(annotations=_READ_ONLY)
async def get_activity_log(
    since: str | None = None,
    date_range: list[str] | None = None,
    cid: int | None = None,
    note_types: list[str] | None = None,
    fetch_content: bool = True,
    max_entries: int = 10,
) -> dict:
    """
    Fetch recent activity log entries (notes, assessments, group notes, etc.).

    Requires either since or date_range to limit results.
    When fetch_content=True (default), retrieves full text content of each note
    (up to max_entries entries). Set max_entries higher for more notes.

    Use get_definitions(category='note_types') to see valid note_types filter values.

    Use this for:
    - "Show me recent notes for patient [CID]"
    - "What was documented in the last 30 days?"
    - "Show me progress notes since January"

    Args:
        since: RFC 2822 date string (e.g. 'Mon, 01 Jan 2025 00:00:00 UTC')
        date_range: List of two RFC 2822 date strings [start, end]
        cid: Filter to one patient (omit for all)
        note_types: List of note type strings to filter by
        fetch_content: Fetch full note text (default True)
        max_entries: Max notes to fetch content for (1-50, default 10)
    """
    from endpoints.log_feed import get_log_feed
    from endpoints.log_entry import get_log_entry

    try:
        params = GetActivityLogInput(
            cid=cid, since=since, date_range=date_range,
            note_types=note_types, fetch_content=fetch_content, max_entries=max_entries,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[get_activity_log] cid=%s since=%s types=%s", cid, since, note_types)

    # Fetch the log feed
    try:
        feed_raw = await run_sync(
            get_log_feed,
            modified=params.since,
            modified_between=params.date_range,
            note_types=params.note_types,
            cid=str(params.cid) if params.cid else None,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    entries = []
    if isinstance(feed_raw, dict):
        data = feed_raw.get("data", {})
        if isinstance(data, dict):
            entries = data.get("logEntries", [])
        elif isinstance(data, list):
            entries = data

    total = len(entries)

    # Optionally fetch full content for the first max_entries entries
    warnings: list[str] = []
    if params.fetch_content and entries:
        subset = entries[: params.max_entries]
        log_ids = [e.get("logId") for e in subset if e.get("logId")]

        content_results = await safe_gather(*[
            run_sync(get_log_entry, log_id=lid) for lid in log_ids
        ])

        def _extract_content(entry: dict) -> str:
            raw = entry.get("content", "")
            if entry.get("type") == "html" and raw:
                raw = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
                raw = re.sub(r"<br\s*/?>", "\n", raw, flags=re.IGNORECASE)
                raw = re.sub(r"<[^>]+>", " ", raw)
                raw = html.unescape(raw)
                raw = raw.replace("\xa0", " ")
                raw = re.sub(r"[ \t]+", " ", raw)
                raw = re.sub(r" *\n *", "\n", raw)
                raw = re.sub(r"\n{3,}", "\n\n", raw)
            return raw.strip()

        content_map: dict[str, str] = {}
        for lid, result in zip(log_ids, content_results):
            if isinstance(result, Exception):
                warnings.append(f"log entry {lid}: {result}")
            elif isinstance(result, dict):
                data = result.get("data", {})
                entry_list = data.get("logEntry", []) if isinstance(data, dict) else []
                if entry_list and isinstance(entry_list[0], dict):
                    content_map[lid] = _extract_content(entry_list[0])

        for entry in subset:
            lid = entry.get("logId")
            if lid in content_map:
                entry["content"] = content_map[lid]

    return make_success({
        "total":              total,
        "fetched_content_for": min(params.max_entries, total) if params.fetch_content else 0,
        "entries":            entries,
    }, warnings)


# ─── create_note ─────────────────────────────────────────────────────────────

class CreateNoteInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    cid:           int  = Field(..., description="Patient CID the note should be created on")
    user_id:       str  = Field(..., description="Staff userId authoring the note. Use get_staff_list() to find valid IDs.")
    content:       str  = Field(..., min_length=1, description="Note text. Plain text only. Only works for basic note types (no T_ or GN_ prefix).")
    document_type: str  = Field("note", description="Note type. 'note' for a basic note. Use get_definitions(category='note_types') for template IDs (T_ prefix) or group note types (GN_ prefix).")
    document_date: str | None = Field(None, description="Note date as YYYY-MM-DDTHH:MM:SS (Central Time). Defaults to now if omitted.")
    signer_list:   list[str] | None = Field(None, description="Additional staff userIds to co-sign. Author is always added automatically.")


@mcp.tool(annotations=_READ_WRITE)
async def create_note(
    cid: int,
    user_id: str,
    content: str,
    document_type: str = "note",
    document_date: str | None = None,
    signer_list: list[str] | None = None,
) -> dict:
    """
    Create a note on a patient's chart in BestNotes.

    IMPORTANT: The content parameter only works for basic note types.
    For template types (document_type starting with 'T_') or group notes
    ('GN_' prefix), content is ignored — BestNotes creates an empty template.

    Always use get_staff_list() to find the correct user_id before calling this.
    The user_id is validated against the staff list before the note is created.

    Returns the logId of the created note on success.

    Args:
        cid: Patient CID
        user_id: Staff userId (from get_staff_list)
        content: Note text content (plain text)
        document_type: Note type string (default 'note')
        document_date: Note date as YYYY-MM-DDTHH:MM:SS (defaults to now)
        signer_list: Additional co-signer userIds
    """
    from endpoints.users import get_users
    from endpoints.put_documentation import put_documentation

    try:
        params = CreateNoteInput(
            cid=cid, user_id=user_id, content=content,
            document_type=document_type, document_date=document_date,
            signer_list=signer_list,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[create_note] cid=%s user=%s type=%s", cid, user_id, document_type)

    # Validate user_id exists
    try:
        users_raw = await run_sync(get_users)
        users = []
        if isinstance(users_raw, dict):
            data = users_raw.get("data", {})
            users = data.get("users", []) if isinstance(data, dict) else []
        valid_ids = {str(u.get("userId")) for u in users if isinstance(u, dict)}
        if str(params.user_id) not in valid_ids:
            return make_error(
                f"User ID '{params.user_id}' not found in BestNotes. "
                "Call get_staff_list() to find valid user IDs.",
                "INVALID_USER",
            )
    except Exception as e:
        return make_error(f"Could not validate user: {e}", "UPSTREAM_ERROR")

    # Create the note
    try:
        result = await run_sync(
            put_documentation,
            user_id=params.user_id,
            cid=params.cid,
            document_type=params.document_type,
            document_date=params.document_date,
            signer_list=params.signer_list,
            content=params.content,
        )
    except ValueError as e:
        return make_error(str(e), "INVALID_INPUT")
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    log_id = None
    if isinstance(result, dict):
        data = result.get("data", result)
        log_id = data.get("logId") or data.get("logid") if isinstance(data, dict) else None

    return make_success({"log_id": log_id, "message": "Note created successfully."})
