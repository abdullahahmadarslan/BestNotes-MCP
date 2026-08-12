from endpoints.base import _post


def get_diagnosis(cid_list: list[int | str]) -> dict:
    """
    Fetch current diagnosis list for one or more patients.
    Returns ICD-10 codes, descriptions, onset dates, and status per CID.
    """
    if not cid_list:
        raise ValueError("cid_list must contain at least one CID.")

    return _post("/api/v1/get/diagnosis", {"cidList": cid_list})
