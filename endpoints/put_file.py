import base64
from pathlib import Path
from endpoints.base import _post


def put_file(
    cid: int | str,
    name: str,
    mime_type: str,
    data_b64: str | None = None,
    file_path: str | None = None,
    reviewer_list: list[str] | None = None,
) -> dict:
    """
    Upload a file to a patient's chart. Max 50MB.
    Provide either data_b64 (already base64-encoded string) or file_path (local path to encode).
    reviewer_list: array of userIds — adds PDF reviewers. Only works for application/pdf.
    mime_type: e.g. "application/pdf", "image/png", "text/plain"
    """
    if not cid:
        raise ValueError("cid is required.")
    if not name:
        raise ValueError("name is required.")
    if not mime_type:
        raise ValueError("mime_type is required.")
    if data_b64 is None and file_path is None:
        raise ValueError("Either data_b64 or file_path is required.")

    if data_b64 is None:
        raw = Path(file_path).read_bytes()
        data_b64 = base64.b64encode(raw).decode("utf-8")

    payload: dict = {
        "cid": str(cid),
        "name": name,
        "type": mime_type,
        "data": data_b64,
    }
    if reviewer_list:
        payload["reviewerList"] = reviewer_list

    return _post("/api/v1/put/file", payload)
