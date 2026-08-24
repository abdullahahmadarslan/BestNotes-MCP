from endpoints.base import _post


def get_appointments(
    scope: str | dict | None = None,
    modified: str | None = None,
    aspect: str | None = None,
    detail: str | None = None,
    output: str = "raw",
    appt_type: list[int] | None = None,
    include_cancelled: bool | None = None,
    include_standard: bool | None = None,
) -> dict:
    """
    Fetch calendar appointments for contacts or staff.

    scope: "today" | "future" | "past" | "YYYY-MM-DD" | {"start": "...", "end": "..."}
    modified: RFC-2822 datetime — returns appointments created/modified since then.
              Also returns deleted appointments. Cannot be used with scope.
    aspect: "user" or "contact"
    detail: userId if aspect="user", CID if aspect="contact"
    output: "raw" (default) or "pretty"
    appt_type: numeric list of appointment type IDs (use with scope or modified)
    include_cancelled: Boolean — only valid with modified
    include_standard: Boolean — only valid with modified
    """
    if scope and modified:
        raise ValueError("Provide scope OR modified, not both.")
    if not scope and not modified:
        raise ValueError("Either scope or modified is required.")

    payload: dict = {"output": output}

    if scope is not None:
        payload["scope"] = scope
    if modified is not None:
        payload["modified"] = modified
    if aspect is not None:
        payload["aspect"] = aspect
    if detail is not None:
        payload["detail"] = str(detail)
    if appt_type is not None:
        payload["apptType"] = appt_type
    if include_cancelled is not None:
        payload["includeCancelled"] = include_cancelled
    if include_standard is not None:
        payload["includeStandard"] = include_standard

    return _post("/api/v1/get/appointments", payload)
