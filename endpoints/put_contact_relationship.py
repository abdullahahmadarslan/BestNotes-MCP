from endpoints.base import _post


def put_contact_relationship(
    primary_cid: int | str,
    related_cid: int | str,
    relationship_type: str = "twoWay",
    relationship_code: str | None = None,
    relationship_other_name: str | None = None,
    primary_referral: bool = False,
    secondary_referral: bool = False,
    referred_out: bool = False,
    emergency_contact: bool = False,
    parent_guardian: bool = False,
    legal_custody: bool = False,
    probation_officer: bool = False,
    case_manager: bool = False,
    sponsor: bool = False,
    information_release: bool = False,
    guarantor: bool = False,
    subscriber: bool = False,
    web_portal: bool = False,
    next_of_kin: bool = False,
) -> dict:
    """
    Create a relationship between two existing contacts.
    relationship_type: "twoWay" (default) or "oneWay"
    relationship_code: 3-letter code from get_relationship_definition (e.g. "MTH", "FTH", "EMC")
    relationship_other_name: required when relationship_code is "OTH" (max 36 chars)
    Returns: { "id": "6787" } — ID of the created relationship.
    """
    if relationship_type not in ("twoWay", "oneWay"):
        raise ValueError("relationship_type must be 'twoWay' or 'oneWay'.")
    if relationship_code == "OTH" and not relationship_other_name:
        raise ValueError("relationship_other_name is required when relationship_code is 'OTH'.")

    relationship: dict = {
        "primaryCid": int(primary_cid),
        "relatedCid": int(related_cid),
        "relationshipType": relationship_type,
    }

    if relationship_code:
        relationship["relationshipCode"] = relationship_code
    if relationship_other_name:
        relationship["relationshipOtherName"] = relationship_other_name

    options = {
        "primaryReferral":    primary_referral,
        "secondaryReferral":  secondary_referral,
        "referredOut":        referred_out,
        "emergencyContact":   emergency_contact,
        "parentGuardian":     parent_guardian,
        "legalCustody":       legal_custody,
        "probationOfficer":   probation_officer,
        "caseManager":        case_manager,
        "sponsor":            sponsor,
        "informationRelease": information_release,
        "guarantor":          guarantor,
        "subscriber":         subscriber,
        "webPortal":          web_portal,
        "nextOfKin":          next_of_kin,
    }
    relationship["options"] = options

    return _post("/api/v1/put/contactRelationship", {"relationship": relationship})
