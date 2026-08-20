from endpoints.base import _post


def get_service_details(
    cid: int | str,
    account_id: str | None = None,
    created: str | None = None,
    created_between: list[str] | None = None,
    modified: str | None = None,
    modified_between: list[str] | None = None,
) -> dict:
    """
    Fetch billed service transaction records for a single patient.
    Only one date filter (created, created_between, modified, modified_between) per request.
    Returns entryId, transactionDate, billCode, charge, deposit, refund,
    discount, units, unitAmount, providerId, modifier1-4, authorizationId.
    """
    date_filters = [created, created_between, modified, modified_between]
    provided = [f for f in date_filters if f is not None]
    if len(provided) > 1:
        raise ValueError("Only one date filter per request: created, created_between, modified, or modified_between.")

    payload: dict = {"cid": int(cid)}
    if account_id is not None:
        payload["accountId"] = account_id
    if created is not None:
        payload["created"] = created
    if created_between is not None:
        payload["createdBetween"] = created_between
    if modified is not None:
        payload["modified"] = modified
    if modified_between is not None:
        payload["modifiedBetween"] = modified_between

    return _post("/api/v1/get/services", payload)
