from endpoints.base import _post


def get_data_form_definition(form_id: str | None = None) -> dict:
    """
    Fetch form schema — field labels, IDs, types, and order.
    Call this first to map fieldIds before calling get_data_form.
    form_id: omit to get all forms; provide to get a specific form.
    Returns formId, formLabel, formDefinition[] with fieldId, fieldType, fieldLabel, fieldOrder.
    """
    payload: dict = {}
    if form_id is not None:
        payload["formId"] = form_id

    return _post("/api/v1/get/dataFormDefinition", payload)
