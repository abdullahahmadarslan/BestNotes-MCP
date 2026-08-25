from endpoints.base import _post


def get_users(active: bool | None = None) -> dict:
    """
    Fetch staff/user accounts for this BestNotes instance.
    active=True returns only active users; False returns only inactive; None returns all.
    Use userId values from results in put_documentation signerList and userId fields.
    """
    payload: dict = {}
    if active is not None:
        payload["active"] = active

    return _post("/api/v1/get/users", payload)
