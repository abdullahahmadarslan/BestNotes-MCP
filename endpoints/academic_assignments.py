from endpoints.base import _post


def get_academic_assignments(
    cid_list: list[int | str],
    ayear: str,
    aterm: str | None = None,
) -> dict:
    """
    Fetch student assignment scores and grades.
    cid_list: one or more student CIDs.
    ayear: academic year string (e.g. "2024-2025") — use get_academic_definition to get valid values.
    aterm: optional academic term filter (e.g. "Fall", "Spring").
    Returns: per-student assignment name, score, points, grade, type, assigndate.
    """
    if not cid_list:
        raise ValueError("cid_list must contain at least one CID.")
    if not ayear:
        raise ValueError("ayear is required.")

    payload: dict = {
        "cidList": [str(c) for c in cid_list],
        "ayear":   ayear,
    }
    if aterm:
        payload["aterm"] = aterm

    return _post("/api/v1/get/eduAssignments", payload)
