"""
get_portal_entries — fetch notes shared to a patient's portal for a related contact.
"""

import logging

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aggregators.utils import make_error, make_success, run_sync
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


class GetPortalEntriesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_cid:    int            = Field(..., description="The patient CID whose portal to check")
    related_cid:   int | None     = Field(None, description="CID of the related contact (family member, guardian) viewing the portal")
    related_email: str | None     = Field(None, description="Email address of the related contact viewing the portal")

    @model_validator(mode="after")
    def exactly_one_related(self):
        provided = [x for x in [self.related_cid, self.related_email] if x is not None]
        if len(provided) == 0:
            raise ValueError("Provide one of: related_cid or related_email.")
        if len(provided) > 1:
            raise ValueError("Provide only one of: related_cid or related_email.")
        return self


@mcp.tool(annotations=_READ_ONLY)
async def get_portal_entries(
    client_cid: int,
    related_cid: int | None = None,
    related_email: str | None = None,
) -> dict:
    """
    Fetch notes that have been shared to a patient's portal for a specific related contact.

    The patient portal allows family members or guardians to view selected notes.
    This tool returns the notes visible to a specific related contact (identified
    by their CID or email address).

    Provide exactly one of related_cid or related_email to identify the portal viewer.

    Args:
        client_cid: The patient CID whose portal to check
        related_cid: CID of the related contact (family/guardian) viewing the portal
        related_email: Email address of the portal viewer
    """
    from endpoints.portal_entries import get_portal_entries as _get_portal_entries

    try:
        params = GetPortalEntriesInput(
            client_cid=client_cid,
            related_cid=related_cid,
            related_email=related_email,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[get_portal_entries] client_cid=%s related=%s/%s", client_cid, related_cid, related_email)

    try:
        result = await run_sync(
            _get_portal_entries,
            client_cid=params.client_cid,
            related_cid=params.related_cid,
            related_email=params.related_email,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    return make_success(result)
