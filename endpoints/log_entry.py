from endpoints.base import _post


def get_log_entry(
    log_id: str,
    created: str | None = None,
    modified: str | None = None,
) -> dict:
    """
    Fetch full content of a single log entry by logId.
    For GN_INCIDENT type notes, response includes contactData[] with discrete
    field values: cid="0" for group-wide data, per-patient CIDs for individual data.
    """
    payload: dict = {"logId": log_id}
    if created is not None:
        payload["created"] = created
    if modified is not None:
        payload["modified"] = modified

    return _post("/api/v1/get/logEntry", payload)
     