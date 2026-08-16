from endpoints.base import _post


def get_asmt_tx_plan(cid_list: list[int | str], plan_id: str) -> dict:
    """
    Fetch a patient's assessment or treatment plan data.
    plan_id must come from get_asmt_tx_plan_definition (e.g. "IA" for Intake Assessment).
    Returns planVersion and planDetails[] with fieldid, fieldValue,
    and x_id/y_id table coordinates where applicable.
    """
    if not cid_list:
        raise ValueError("cid_list must contain at least one CID.")
    if not plan_id:
        raise ValueError("plan_id is required.")

    return _post("/api/v1/get/asmtTxPlan", {
        "cidList": [str(c) for c in cid_list],
        "planId": plan_id,
    })
