import os
from mcp.server.fastmcp import FastMCP

_server_url = os.getenv("MCP_SERVER_URL")

oauth_provider = None

if _server_url:
    from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
    from oauth_provider import SimpleOAuthProvider

    oauth_provider = SimpleOAuthProvider()
    mcp = FastMCP(
        "bestnotes_mcp",
        auth=AuthSettings(
            issuer_url=_server_url,
            client_registration_options=ClientRegistrationOptions(
                enabled=True,
                valid_scopes=["mcp"],
                default_scopes=["mcp"],
            ),
            resource_server_url=_server_url,
        ),
        auth_server_provider=oauth_provider,
    )
else:
    mcp = FastMCP("bestnotes_mcp")
