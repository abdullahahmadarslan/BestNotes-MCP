from endpoints.base import _post


def get_log_feed(
    modified: str | None = None,
    modified_between: list[str] | None = None,
    note_types: list[str] | None = None,
    cid: int | str | None = None,
) -> dict:
    """
    Fetch summary list of activity log entries.
    Exactly one of modified or modified_between is required (not both).
    note_types: list of logType strings from get_log_type_definition.
    cid: filter to a single contact.
    """
    if modified and modified_between:
        raise ValueError("Provide modified OR modified_between, not both.")
    if not modified and not modified_between:
        raise ValueError("Either modified or modified_between is required.")

    payload: dict = {}
    if modified:
        payload["modified"] = modified
    if modified_between:
        payload["modifiedBetween"] = modified_between
    if note_types:
        payload["noteTypes"] = note_types
    if cid is not None:
        payload["cid"] = str(cid)

    return _post("/api/v1/get/logFeed", payload)
