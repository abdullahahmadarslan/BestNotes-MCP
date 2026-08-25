"""
get_staff_list — fetch BestNotes staff accounts and their user IDs.
"""

from pydantic import BaseModel, ConfigDict, Field

from aggregators.utils import make_success, make_error, run_sync
from tools._mcp import mcp

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


class GetStaffListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active_only: bool = Field(
        True,
        description="Return only active staff (recommended). Set False to include inactive/former users.",
    )


@mcp.tool(annotations=_READ_ONLY)
async def get_staff_list(active_only: bool = True) -> dict:
    """
    Return BestNotes staff user accounts with their IDs.

    Use this to find the userId required by create_note, or to filter appointments
    by a specific staff member. Returns userId, full name, email, and user type.

    Set active_only=False to include inactive/former staff.
    """
    from endpoints.users import get_users

    try:
        raw = await run_sync(get_users, active=True if active_only else None)
    except Exception as e:
        return make_error(f"Failed to fetch staff: {e}")

    users = []
    if isinstance(raw, dict):
        data = raw.get("data", raw)
        users = data.get("users", []) if isinstance(data, dict) else []

    simplified = [
        {
            "userId":           u.get("userId"),
            "name":             u.get("userFullName") or f"{u.get('userFirstName', '')} {u.get('userLastName', '')}".strip(),
            "email":            u.get("userEmailAddress"),
            "type":             u.get("userType"),
            "permissionGroup":  u.get("userPermissionGroup"),
            "active":           u.get("userActive"),
        }
        for u in users
        if isinstance(u, dict)
    ]

    return make_success({"count": len(simplified), "staff": simplified})
