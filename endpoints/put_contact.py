from endpoints.base import _post


def put_contact(
    contact_type: str,
    initial_contact: str,
    access_tags: list[str] | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    middle_name: str | None = None,
    company: str | None = None,
    dob: str | None = None,
    gender: str | None = None,
    doa: str | None = None,
    edoa: str | None = None,
    dod: str | None = None,
    edod: str | None = None,
    email1: str | None = None,
    email2: str | None = None,
    phone1: str | None = None,
    phone2: str | None = None,
    phone3: str | None = None,
    phone4: str | None = None,
    address1a: str | None = None,
    city1: str | None = None,
    state1: str | None = None,
    zip1: str | None = None,
    country1: str | None = None,
    ethnic: str | None = None,
    race: str | None = None,
    preferred_language: str | None = None,
    preferred_pronouns: str | None = None,
    gender_identity: str | None = None,
    referral_category: str | None = None,
    tags: list[str] | None = None,
    active: int = 1,
    alt_id: str | None = None,
    global_id: str | None = None,
) -> dict:
    """
    Create a NEW contact in BestNotes. Does NOT update existing contacts.
    contact_type: "client", "regular", or "business"
    initial_contact: YYYY-MM-DD (required)
    access_tags: defaults to ["Global"] if not provided.
    company required for business type; first_name + last_name required for client/regular.
    Duplicate check: rejects if firstName+middleName+lastName+gender+dob match a
    contact created in the last hour.
    Returns: { "cid": "1234" }
    """
    if contact_type not in ("client", "regular", "business"):
        raise ValueError("contact_type must be 'client', 'regular', or 'business'.")
    if contact_type == "business" and not company:
        raise ValueError("company is required for business type.")
    if contact_type in ("client", "regular") and not (first_name and last_name):
        raise ValueError("first_name and last_name are required for client/regular type.")

    contact: dict = {
        "type": contact_type,
        "initialContact": initial_contact,
        "active": active,
        "accessTags": access_tags or ["Global"],
    }

    if first_name:   contact["firstName"]          = first_name
    if last_name:    contact["lastName"]            = last_name
    if middle_name:  contact["middleName"]          = middle_name
    if company:      contact["company"]             = company
    if dob:          contact["dob"]                 = dob
    if gender:       contact["gender"]              = gender
    if doa:          contact["doa"]                 = doa
    if edoa:         contact["edoa"]                = edoa
    if dod:          contact["dod"]                 = dod
    if edod:         contact["edod"]                = edod
    if email1:       contact["email1"]              = email1
    if email2:       contact["email2"]              = email2
    if phone1:       contact["phone1"]              = phone1
    if phone2:       contact["phone2"]              = phone2
    if phone3:       contact["phone3"]              = phone3
    if phone4:       contact["phone4"]              = phone4
    if address1a:    contact["address1a"]           = address1a
    if city1:        contact["city1"]               = city1
    if state1:       contact["state1"]              = state1
    if zip1:         contact["zip1"]                = zip1
    if country1:     contact["country1"]            = country1
    if ethnic:       contact["ethnic"]              = ethnic
    if race:         contact["race"]                = race
    if preferred_language:  contact["preferredLanguage"]  = preferred_language
    if preferred_pronouns:  contact["preferredPronouns"]  = preferred_pronouns
    if gender_identity:     contact["genderIdentity"]     = gender_identity
    if referral_category:   contact["referralCategory"]   = referral_category
    if tags:                contact["tags"]               = tags
    if alt_id:              contact["altid"]              = alt_id
    if global_id:           contact["globalId"]           = global_id

    return _post("/api/v1/put/contact", {"contact": contact})
