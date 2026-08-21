"""
Financial tools:
- get_financial_info    — ledger balance + payers + insurance authorizations
- get_billing_history   — billed service transaction records for a patient
"""

import logging

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aggregators.utils import make_error, make_success, run_sync, safe_gather
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


# ─── get_financial_info ───────────────────────────────────────────────────────

@mcp.tool(annotations=_READ_ONLY)
async def get_financial_info(
    cid: int,
    include_auths: bool = True,
    include_inactive_payers: bool = False,
) -> dict:
    """
    Fetch a patient's financial summary: current balance and insurance payers.

    Balance interpretation:
    - Positive value: patient owes money
    - Negative value: account has a credit (patient is owed money)
    - Zero: account is settled

    With include_auths=True (default), includes insurance authorization records
    showing approved units and units used per authorization.

    Use this for:
    - "What's the balance for patient [CID]?"
    - "Who is this patient's insurance?"
    - "Show me the financial info"

    Args:
        cid: Patient CID
        include_auths: Include insurance authorization records (units available/used)
        include_inactive_payers: Include expired or inactive payer records
    """
    from endpoints.ledger import get_ledger_balance
    from endpoints.payers import get_payers

    log.info("[get_financial_info] cid=%s auths=%s", cid, include_auths)

    balance_result, payers_result = await safe_gather(
        run_sync(get_ledger_balance, cid=cid),
        run_sync(get_payers, cid=cid, include_auths=include_auths, include_inactive=include_inactive_payers),
    )

    warnings: list[str] = []
    balance = None
    payers = None

    if isinstance(balance_result, Exception):
        warnings.append(f"balance: {balance_result}")
    else:
        balance = balance_result

    if isinstance(payers_result, Exception):
        warnings.append(f"payers: {payers_result}")
    else:
        payers = payers_result

    return make_success({"balance": balance, "payers": payers}, warnings)


# ─── get_billing_history ──────────────────────────────────────────────────────

class GetBillingHistoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cid:          int
    since:        str | None       = Field(None, description="RFC 2822 date — services modified since this date")
    date_range:   list[str] | None = Field(None, description="Two RFC 2822 dates [start, end] for modified-between query")
    created_since: str | None      = Field(None, description="RFC 2822 date — services created since this date")

    @model_validator(mode="after")
    def one_date_filter(self):
        provided = [x for x in [self.since, self.date_range, self.created_since] if x is not None]
        if len(provided) > 1:
            raise ValueError("Provide only one date filter: since, date_range, or created_since.")
        return self


@mcp.tool(annotations=_READ_ONLY)
async def get_billing_history(
    cid: int,
    since: str | None = None,
    date_range: list[str] | None = None,
    created_since: str | None = None,
) -> dict:
    """
    Fetch billed service transaction records for a patient.

    Returns service entries with: transaction date, billing code, charge amount,
    deposit, refund, discount, units, unit amount, provider ID, and modifiers.

    Provide at most one date filter:
    - since: services modified since an RFC 2822 date
    - date_range: [start, end] RFC 2822 dates for modified-between range
    - created_since: services created since an RFC 2822 date
    - Omit all for all records (may be large)

    Args:
        cid: Patient CID
        since: RFC 2822 modified-since date
        date_range: [start, end] RFC 2822 date range
        created_since: RFC 2822 created-since date
    """
    from endpoints.service_details import get_service_details

    try:
        params = GetBillingHistoryInput(cid=cid, since=since, date_range=date_range, created_since=created_since)
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[get_billing_history] cid=%s since=%s range=%s created=%s", cid, since, date_range, created_since)

    try:
        result = await run_sync(
            get_service_details,
            cid=params.cid,
            modified=params.since,
            modified_between=params.date_range,
            created=params.created_since,
        )
    except Exception as e:
        return make_error(f"BestNotes error: {e}", "UPSTREAM_ERROR")

    return make_success(result)
