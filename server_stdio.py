"""
Stdio entry point for Claude Desktop MCP integration.
Claude Desktop launches this directly — it communicates over stdin/stdout.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

import tools.patient
import tools.clinical
import tools.notes
import tools.appointments
import tools.financial
import tools.forms
import tools.academic
import tools.staff
import tools.definitions
import tools.portal

from tools._mcp import mcp

mcp.run()
