from endpoints.base import _post


def get_portal_entries(
    client_cid: int | str | None = None,
    client_alt_id: str | None = None,
    related_cid: int | str | None = None,
    related_alt_id: str | None = None,
    related_email: str | None = None,
) -> dict:
    """
    Fetch notes shared to a patient's portal for a specific related contact.
    Exactly one of client_cid or client_alt_id must be provided.
    Exactly one of related_cid, related_alt_id, or related_email must be provided.
    Returns: array of log summaries visible to that related contact.
    """
    client_ids = [x for x in [client_cid, client_alt_id] if x is not None]
    if len(client_ids) == 0:
        raise ValueError("One of client_cid or client_alt_id is required.")
    if len(client_ids) > 1:
        raise ValueError("Provide only one of client_cid or client_alt_id, not both.")

    related_ids = [x for x in [related_cid, related_alt_id, related_email] if x is not None]
    if len(related_ids) == 0:
        raise ValueError("One of related_cid, related_alt_id, or related_email is required.")
    if len(related_ids) > 1:
        raise ValueError("Provide only one of related_cid, related_alt_id, or related_email.")

    payload: dict = {}
    if client_cid is not None:
        payload["clientCID"] = int(client_cid)
    if client_alt_id is not None:
        payload["clientALTID"] = client_alt_id
    if related_cid is not None:
        payload["relatedCID"] = int(related_cid)
    if related_alt_id is not None:
        payload["relatedALTID"] = related_alt_id
    if related_email is not None:
        payload["relatedEMAIL"] = related_email

    return _post("/api/v1/get/portalEntries", payload)
