from endpoints.base import _post


def get_allergies(cid: int | str, modified: str | None = None) -> dict:
    """
    Fetch allergy list for a single patient.
    modified: RFC 2822 date string — returns only allergies changed since that date.
    """
    payload: dict = {"cid": str(cid)}
    if modified is not None:
        payload["modified"] = modified

    return _post("/api/v1/get/allergies", payload)
