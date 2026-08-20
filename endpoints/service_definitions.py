from endpoints.base import _post


def get_service_definitions(
    account_id: str | None = None,
    include_fee_schedules: bool = False,
) -> dict:
    """
    Fetch billing service codes, modifiers, and fee schedules for the account.
    account_id: optional — filter to a single billing account.
    include_fee_schedules: True to include per-service fee schedule rates.
    Returns feeScheduleDetails[], codeModifiers[], servicesDefinitions[]
    with officeCode, procedureCode, description, billRate, payRate, modifiers[].
    """
    payload: dict = {}
    if account_id is not None:
        payload["accountId"] = account_id
    if include_fee_schedules:
        payload["includeFeeSchedules"] = True

    return _post("/api/v1/get/servicesDefinitions", payload)
