from endpoints.base import _post


def get_relationship_definition() -> dict:
    """
    Fetch all relationship type codes for this account.
    Use returned codes as relationshipCode in put_contact_relationship.
    Returns: [{ "code": "MTH", "name": "Mother" }, { "code": "EMC", "name": "Emergency contact" }, ...]
    Special code "OTH" requires relationshipOtherName when used in put_contact_relationship.
    """
    return _post("/api/v1/get/relationshipDefinition", {})
