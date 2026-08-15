from endpoints.base import _post


def get_vitals(cid: int | str) -> dict:
    """
    Fetch vital sign entries for a single patient.
    Returns BP (standing/sitting/lying), pulse, weight, BMI,
    temperature, oxygen, respiration. Dates in ISO 8601 format.
    """
    return _post("/api/v1/get/vitals", {"cid": str(cid)})
