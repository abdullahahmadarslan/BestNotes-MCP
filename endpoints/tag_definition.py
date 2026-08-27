from endpoints.base import _post


def get_tag_definition() -> dict:
    """
    Fetch all tag definitions for this account.
    Returns three categories:
    - accessTags[]: system access tags (LOC_ prefix e.g. LOC_Global, LOC_Current)
    - fixedTags[]: fixed company tags — these can be set in put_contact
    - userTags[]: user-created tags
    LOC_ prefix can be included or omitted when passing to put_contact — validated either way.
    """
    return _post("/api/v1/get/tagDefinition", {})
