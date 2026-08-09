from endpoints.base import _post


def get_contact(
    cid_list: list[int] | None = None,
    modified: str | None = None,
    modified_between: list[str] | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    dob: str | None = None,
    active: bool | None = None,
    program_id: str | None = None,
    get_related: bool = False,
    get_level_of_care: bool = False,
    get_sms_opt_in_status: bool = False,
) -> dict:
    """
    Fetch contact/patient records. At least one of: cid_list, modified,
    modified_between, first_name, last_name, or dob is required.
    active and program_id must be paired with another filter.
    """
    payload: dict = {}

    if cid_list is not None:
        payload["cidList"] = cid_list
    if modified is not None:
        payload["modified"] = modified
    if modified_between is not None:
        payload["modifiedBetween"] = modified_between
    if first_name is not None:
        payload["firstName"] = first_name
    if last_name is not None:
        payload["lastName"] = last_name
    if dob is not None:
        payload["dob"] = dob
    if active is not None:
        payload["active"] = active
    if program_id is not None:
        payload["programId"] = program_id
    if get_related:
        payload["getRelated"] = True
    if get_level_of_care:
        payload["getLevelOfCare"] = True
    if get_sms_opt_in_status:
        payload["getSmsOptInStatus"] = True

    if not payload:
        raise ValueError("At least one filter parameter is required for get_contact.")

    return _post("/api/v1/get/contact", payload)
