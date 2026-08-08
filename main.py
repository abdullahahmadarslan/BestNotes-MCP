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

from tools._mcp import mcp

from fastapi import FastAPI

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


app.mount("", mcp_asgi_app)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
