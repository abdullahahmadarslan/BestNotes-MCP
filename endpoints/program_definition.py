from endpoints.base import _post


def get_program_definition() -> dict:
    """
    Fetch all program/level-of-care definitions for this account.
    Use returned id values as programId filter in get_contact
    to retrieve contacts enrolled in a specific program.
    Returns: { "programs": [{ "id": "3", "program": "Hospitalization" }, ...] }
    """
    return _post("/api/v1/get/programDefinition", {})
