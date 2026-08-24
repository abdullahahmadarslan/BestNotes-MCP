from endpoints.base import _post


def put_contact_datafield(contact_data: list[dict]) -> dict:
    """
    Add or update Data Form field values for one or more contacts.
    Use get_data_form_definition first to get valid fieldIds.

    contact_data format:
    [
        {
            "cid": "726",
            "fieldValues": [
                { "fieldId": "10091", "fieldValue": "Text value" },          # text
                { "fieldId": "10093", "fieldValue": "2016-05-23" },           # date YYYY-MM-DD
                { "fieldId": "10094", "fieldValue": "1" },                    # checkbox 1/0
                { "fieldId": "10095", "fieldValue": "Selected Option" },      # select box
                { "fieldId": "10096", "fieldValue": "Option1^Option2^" },     # multi-select (caret-delimited)
            ]
        }
    ]

    Returns numberContacts, numberFields processed,
    warnings[] and errors[] for invalid values (non-fatal).
    """
    if not contact_data:
        raise ValueError("contact_data must contain at least one entry.")
    for entry in contact_data:
        if "cid" not in entry:
            raise ValueError("Each contact_data entry must have a 'cid' field.")
        if "fieldValues" not in entry or not entry["fieldValues"]:
            raise ValueError(f"contact_data entry for cid {entry.get('cid')} must have fieldValues.")

    return _post("/api/v1/put/datafield", {"contactData": contact_data})
