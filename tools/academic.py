"""
get_academic_records — enrollment and assignment records for student patients.
"""

import logging

from pydantic import BaseModel, ConfigDict, Field

from aggregators.utils import make_error, make_success, run_sync, safe_gather
from tools._mcp import mcp

log = logging.getLogger(__name__)

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}


class GetAcademicRecordsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cid:              int  = Field(..., description="Student patient CID")
    academic_year:    str  = Field(..., min_length=1, description="Academic year string, e.g. '2024-2025'. Use get_definitions(category='academic') for valid values.")
    academic_term:    str  = Field(..., min_length=1, description="Term string, e.g. 'Fall', 'Spring'. Use get_definitions(category='academic') for valid values.")
    include_assignments: bool = Field(True, description="Also fetch assignment scores and grades.")


@mcp.tool(annotations=_READ_ONLY)
async def get_academic_records(
    cid: int,
    academic_year: str,
    academic_term: str,
    include_assignments: bool = True,
) -> dict:
    """
    Fetch academic enrollment and assignment records for a student patient.

    Use get_definitions(category='academic') first to get valid academic years,
    terms, departments, and class sections for this account.

    Returns:
    - Enrollment records: section IDs, grades, enrollment dates
    - Assignment records (if include_assignments=True): assignment names, scores,
      points, grades, types, and dates

    Args:
        cid: Student patient CID
        academic_year: Academic year (e.g. '2024-2025')
        academic_term: Academic term (e.g. 'Fall', 'Spring')
        include_assignments: Also fetch assignment scores (default True)
    """
    from endpoints.academic_enrollment import get_academic_enrollment
    from endpoints.academic_assignments import get_academic_assignments

    try:
        params = GetAcademicRecordsInput(
            cid=cid,
            academic_year=academic_year,
            academic_term=academic_term,
            include_assignments=include_assignments,
        )
    except Exception as e:
        return make_error(str(e), "INVALID_INPUT")

    log.info("[get_academic_records] cid=%s year=%s term=%s", cid, academic_year, academic_term)

    if params.include_assignments:
        enrollment_result, assignments_result = await safe_gather(
            run_sync(get_academic_enrollment, cid_list=[params.cid], ayear=params.academic_year, aterm=params.academic_term),
            run_sync(get_academic_assignments, cid_list=[params.cid], ayear=params.academic_year, aterm=params.academic_term),
        )
    else:
        assignments_result = None
        (enrollment_result,) = await safe_gather(
            run_sync(get_academic_enrollment, cid_list=[params.cid], ayear=params.academic_year, aterm=params.academic_term),
        )

    warnings: list[str] = []
    data: dict = {}

    if isinstance(enrollment_result, Exception):
        warnings.append(f"enrollment: {enrollment_result}")
        data["enrollment"] = None
    else:
        data["enrollment"] = enrollment_result

    if params.include_assignments:
        if isinstance(assignments_result, Exception):
            warnings.append(f"assignments: {assignments_result}")
            data["assignments"] = None
        else:
            data["assignments"] = assignments_result

    return make_success(data, warnings)
