from endpoints.base import _post


def put_documentation(
    user_id: str,
    cid: int | str | None = None,
    cid_list: list[int | str] | None = None,
    document_type: str | None = None,
    document_group_id: int | None = None,
    document_date: str | None = None,
    signer_list: list[str] | None = None,
    content: str | None = None,
) -> dict:
    """
    Create a note, template, or group note on a patient's chart.

    cid: single patient CID (for individual notes/templates)
    cid_list: array of CIDs (for group notes — use with document_group_id)
    user_id: assigned user — auto-added as signer (required)
    document_type: from get_log_type_definition. e.g. "note", "T_xxxxx", "GN_xxxxx"
    document_group_id: group session ID (for GN_ group notes)
    document_date: CT datetime string "YYYY-MM-DDTHH:MM:SS"
    signer_list: additional userIds to add as signers (user_id auto-included)
    content: plain text for basic note types only (no HTML, not for templates/groups)

    Returns logId for individual notes, groupSessionId for group notes.
    """
    if cid is None and not cid_list:
        raise ValueError("Either cid or cid_list is required.")
    if document_type is None and document_group_id is None:
        raise ValueError("Either document_type or document_group_id is required.")

    document: dict = {"userId": user_id}

    if cid is not None:
        document["cid"] = int(cid)
    if cid_list:
        document["cidList"] = [int(c) for c in cid_list]
    if document_type is not None:
        document["documentType"] = document_type
    if document_group_id is not None:
        document["documentGroupId"] = document_group_id
    if document_date is not None:
        document["documentDate"] = document_date
    if signer_list:
        document["signerList"] = signer_list
    if content is not None:
        document["content"] = content

    return _post("/api/v1/put/documentation", {"document": document})
