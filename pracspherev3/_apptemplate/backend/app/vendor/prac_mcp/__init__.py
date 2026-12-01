"""prac_mcp: serve a PracSphere app's tools over MCP (PLATFORM-CONTRACTS.md contract 9).

Vendor this folder into an app as `app/vendor/prac_mcp/` (relative imports only; needs FastAPI). Canonical copy:
`pracSI/pracMCP/sdk/prac_mcp/`. Change it there and copy it to the apps; never edit an app's copy.
"""
from .server import McpServer, Tool, ToolError, LEVELS, DATA_CLASSES  # noqa: F401

__version__ = "1.0.0"
