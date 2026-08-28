from endpoints.base import _post


def get_academic_period_definition() -> dict:
    """
    Fetch class period schedule definitions for this account.
    Returns: [{ "periodID": "1", "period": "Period 1", "periodStart": "08:00", "periodEnd": "09:00" }, ...]
    Use periodID to cross-reference with academic enrollment/assignment data.
    """
    return _post("/api/v1/get/eduPeriods", {})
