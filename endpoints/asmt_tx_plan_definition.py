from endpoints.base import _post


def get_asmt_tx_plan_definition() -> dict:
    """
    Fetch schema/structure of all assessment and treatment planning tabs.
    Call this first to get planId values and field label mappings,
    then use planId in get_asmt_tx_plan to fetch actual patient data.
    Returns planid, planLabel, planVersion, planDetails[] per plan.
    """
    return _post("/api/v1/get/asmtTxPlanDefinition", {})
