from endpoints.base import _post


def get_log_type_definition() -> dict:
    """
    Fetch all activity log types for this account.
    Must be called before get_log_feed to know valid noteTypes values.
    Group notes are prefixed GN_ and include associatedGroups[].
    """
    return _post("/api/v1/get/logTypeDefinition", {})
