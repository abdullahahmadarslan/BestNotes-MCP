from endpoints.base import _post


def get_academic_enrollment(
    cid_list: list[int | str],
    ayear: str,
    aterm: str,
) -> dict:
    """
    Fetch student academic enrollment records.
    cid_list: one or more student CIDs.
    ayear: academic year string (e.g. "2024-2025") — use get_academic_definition to get valid values.
    aterm: academic term (e.g. "Fall", "Spring") — use get_academic_definition to get valid values.
    Returns: per-student sectionID, term info, grades, enrollment dates.
    """
    if not cid_list:
        raise ValueError("cid_list must contain at least one CID.")
    if not ayear:
        raise ValueError("ayear is required.")
    if not aterm:
        raise ValueError("aterm is required.")

    return _post("/api/v1/get/eduEnrollment", {
        "cidList": [str(c) for c in cid_list],
        "ayear":   ayear,
        "aterm":   aterm,
    })
