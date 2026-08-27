from endpoints.base import _post


def get_academic_definition() -> dict:
    """
    Fetch academic year definitions — departments, classes, and sections.
    Each sectionID is unique and used in academic enrollment/assignment queries.
    Returns: sectionID, ayear, year, department, class, teacher, seats, period, location.
    """
    return _post("/api/v1/get/eduDefinition", {})
