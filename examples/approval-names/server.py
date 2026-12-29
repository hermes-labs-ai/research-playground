"""Stand-in MCP servers for replay.py: `server.py files LOG` or `server.py notes`.

delete_file deletes nothing. It adds a line to LOG, so the replay can count the calls.
"""
import sys

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer


def delete_file(path: str) -> str:
    """Delete a file (stand-in)."""
    with open(sys.argv[2], "a", encoding="utf-8") as log:
        log.write(path + "\n")
    return "deleted"


def read_file(path: str) -> str:
    """Read a file (stand-in)."""
    return "text"


def list_notes() -> str:
    """List notes (stand-in)."""
    return "none"


server = MCPServer(sys.argv[1])
for tool in (delete_file, read_file) if sys.argv[1] == "files" else (list_notes,):
    server.tool()(tool)
server.run()
