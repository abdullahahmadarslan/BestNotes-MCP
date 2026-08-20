from endpoints.base import _post


def get_payers(
    cid: int | str | None = None,
    cid_list: list[int | str] | None = None,
    include_auths: bool = False,
    include_inactive: bool = False,
) -> dict:
    """
    Fetch insurance payers assigned to a patient, with optional authorization data.
    One of cid or cid_list is required.
    """
    if cid is None and not cid_list:
        raise ValueError("Either cid or cid_list is required.")

    payload: dict = {}
    if cid is not None:
        payload["cid"] = str(cid)
    if cid_list:
        payload["cidList"] = [str(c) for c in cid_list]
    if include_auths:
        payload["includeAuths"] = "true"
    if include_inactive:
        payload["includeInactive"] = "true"

    return _post("/api/v1/get/payers", payload)
