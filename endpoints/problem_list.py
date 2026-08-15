from endpoints.base import _post


def get_problem_list(
    cid: int | str,
    include_inactive: bool = False,
    include_details: bool = False,
) -> dict:
    """
    Fetch clinical problem list for a single patient.
    include_details=True returns goals, objectives, and interventions per problem.
    """
    payload: dict = {"cid": int(cid)}
    if include_inactive:
        payload["includeInactive"] = True
    if include_details:
        payload["includeDetails"] = True

    return _post("/api/v1/get/problemList", payload)
