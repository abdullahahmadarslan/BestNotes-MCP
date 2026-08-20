from endpoints.base import _post


def get_ledger_balance(cid: int | str) -> dict:
    """
    Fetch current ledger balance for a single patient.
    Positive balance = patient owes; negative = owed to patient.
    """
    return _post("/api/v1/get/ledgerBalance", {"cid": str(cid)})
