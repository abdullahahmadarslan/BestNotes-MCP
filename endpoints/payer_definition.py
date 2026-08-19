from endpoints.base import _post


def get_payer_definition() -> dict:
    """
    Fetch all payers (active and inactive) configured in this account.
    Use payerId values for billing lookups and payer-level reporting.
    Returns payerId, payerName, hcfaPayerId, ubPayerId, address, phone,
    tradingPartnerNumber, active flag per payer.
    """
    return _post("/api/v1/get/payerDefinition", {})
