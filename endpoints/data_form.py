from endpoints.base import _post


def get_data_form(
    cid_list: list[int | str] | None = None,
    modified: str | None = None,
    form_id: str | None = None,
) -> dict:
    """
    Fetch actual data form field values for one or more patients.
    At least one of cid_list or modified is required.
    form_id: optional — filter to a specific form.
    Returns per contact: fieldId + fieldValue pairs.
    sessionId is included for incident report entries.
    """
    if not cid_list and not modified:
        raise ValueError("At least one of cid_list or modified is required.")

    payload: dict = {}
    if cid_list:
        payload["cidList"] = [str(c) for c in cid_list]
    if modified:
        payload["modified"] = modified
    if form_id:
        payload["formId"] = form_id

    return _post("/api/v1/get/dataForm", payload)
