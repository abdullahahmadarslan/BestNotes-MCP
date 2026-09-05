"""
BestNotes MCP Server — entry point.

Registers all 19 Claude-callable tools via FastMCP and mounts alongside
a FastAPI health check endpoint.

Run locally:
    cd /Users/dev/Documents/BestNotes-MCP
    venv/bin/python main.py

Inspect tools interactively:
    venv/bin/mcp dev main.py
"""

import contextlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

# On EC2: pull credentials from Secrets Manager (falls back to .env locally)
try:
    from load_secrets import load_secrets
    load_secrets()
except Exception:
    pass

# ── Import all tool modules (registers @mcp.tool decorators as side-effect) ──
import tools.patient        # search_patient, get_patient_info, get_patient_summary, register_patient, link_contacts
import tools.clinical       # get_clinical_snapshot, get_problem_list, get_treatment_plan
import tools.notes          # get_activity_log, create_note
import tools.appointments   # get_appointments
import tools.financial      # get_financial_info, get_billing_history
import tools.forms          # get_form_data, update_form_data
import tools.academic       # get_academic_records
import tools.staff          # get_staff_list
import tools.definitions    # get_definitions
import tools.portal         # get_portal_entries

from tools._mcp import mcp, oauth_provider

import os
import secrets
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

# Initialise the MCP ASGI sub-app (creates the session_manager lazily)
mcp_asgi_app = mcp.streamable_http_app()


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="BestNotes MCP Server",
    description="MCP server connecting BestNotes EHR to Claude",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health():
    return {"status": "ok", "service": "bestnotes-mcp"}


def _login_page(key: str, error: str = "") -> str:
    error_html = f'<p class="error">{error}</p>' if error else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>BestNotes MCP — Connect</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #f5f5f5; display: flex;
            justify-content: center; align-items: center; min-height: 100vh; margin: 0; }}
    .card {{ background: white; padding: 2.5rem; border-radius: 12px;
             box-shadow: 0 2px 12px rgba(0,0,0,0.1); width: 100%; max-width: 360px; }}
    h1 {{ font-size: 1.2rem; margin: 0 0 0.4rem; color: #111; }}
    p {{ color: #666; font-size: 0.9rem; margin: 0 0 1.5rem; }}
    input {{ width: 100%; padding: 0.65rem 0.8rem; border: 1px solid #ddd;
             border-radius: 8px; font-size: 0.95rem; box-sizing: border-box; }}
    button {{ width: 100%; padding: 0.7rem; background: #2563eb; color: white;
              border: none; border-radius: 8px; font-size: 0.95rem;
              cursor: pointer; margin-top: 0.8rem; }}
    button:hover {{ background: #1d4ed8; }}
    .error {{ color: #dc2626; font-size: 0.85rem; margin: 0.5rem 0 0; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>BestNotes MCP</h1>
    <p>Enter the access token to connect Claude to BestNotes.</p>
    <form method="post" action="/oauth/login">
      <input type="hidden" name="key" value="{key}">
      <input type="password" name="token" placeholder="Access token" autofocus required>
      <button type="submit">Connect</button>
      {error_html}
    </form>
  </div>
</body>
</html>"""


@app.get("/oauth/login", response_class=HTMLResponse)
def oauth_login_get(key: str):
    return _login_page(key)


@app.post("/oauth/login")
def oauth_login_post(key: str = Form(...), token: str = Form(...)):
    expected = os.environ.get("MCP_ACCESS_TOKEN", "")
    if not expected or not secrets.compare_digest(token, expected):
        return HTMLResponse(_login_page(key, error="Invalid token. Please try again."), status_code=401)

    if oauth_provider is None:
        return HTMLResponse("OAuth not enabled on this server.", status_code=500)

    redirect_uri = oauth_provider.complete_pending(key)
    if redirect_uri is None:
        return HTMLResponse("Session expired. Please try connecting again.", status_code=400)

    return RedirectResponse(redirect_uri, status_code=302)


app.mount("", mcp_asgi_app)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
