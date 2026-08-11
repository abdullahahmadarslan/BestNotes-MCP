"""
Patient-specific aggregation: build_patient_summary (M4).

Generic utilities (make_success, run_sync, etc.) live in aggregators.utils.
"""

import logging

from aggregators.utils import (
    days_ago_rfc2822,
    extract_contacts,
    make_error,
    make_success,
    run_sync,
    safe_gather,
)

log = logging.getLogger(__name__)


async def build_patient_summary(
    cid: int,
    activity_lookback_days: int = 90,
    include_problem_details: bool = True,
    include_inactive_payers: bool = False,
) -> dict:
    """
    Fetch a full patient profile by calling 10 endpoints concurrently.
    Returns partial data on individual failures (with warnings[]).
    """
    from endpoints.contact import get_contact
    from endpoints.diagnosis import get_diagnosis
    from endpoints.medications import get_medications
    from endpoints.allergies import get_allergies
    from endpoints.vitals import get_vitals
    from endpoints.ledger import get_ledger_balance
    from endpoints.problem_list import get_problem_list
    from endpoints.payers import get_payers
    from endpoints.log_feed import get_log_feed
    from endpoints.appointments import get_appointments

    log.info("[get_patient_summary] fetching CID=%s lookback=%d days", cid, activity_lookback_days)

    since = days_ago_rfc2822(activity_lookback_days)

    results = await safe_gather(
        run_sync(get_contact, cid_list=[cid], get_level_of_care=True, get_related=True),
        run_sync(get_diagnosis, cid_list=[cid]),
        run_sync(get_medications, cid=cid),
        run_sync(get_allergies, cid=cid),
        run_sync(get_vitals, cid=cid),
        run_sync(get_ledger_balance, cid=cid),
        run_sync(get_problem_list, cid=cid, include_details=include_problem_details, include_inactive=False),
        run_sync(get_payers, cid=cid, include_auths=True, include_inactive=include_inactive_payers),
        run_sync(get_log_feed, cid=cid, modified=since),
        run_sync(get_appointments, scope="future", aspect="contact", detail=str(cid), output="pretty"),
    )

    labels = [
        "demographics", "diagnoses", "medications", "allergies", "vitals", "balance",
        "problem_list", "payers", "recent_activity", "upcoming_appointments",
    ]
    data: dict = {}
    warnings: list[str] = []

    for label, result in zip(labels, results):
        if isinstance(result, Exception):
            warnings.append(f"{label}: {type(result).__name__}: {result}")
            data[label] = None
        else:
            data[label] = result

    # Unwrap demographics to the contact record itself
    if data.get("demographics"):
        contacts = extract_contacts(data["demographics"])
        data["demographics"] = contacts[0] if contacts else None
        if not data["demographics"]:
            return make_error(
                f"Patient with CID {cid} not found.",
                error_code="PATIENT_NOT_FOUND",
                warnings=warnings,
            )

    return make_success(data, warnings)
