"""Local synthetic MCP server, JSON-RPC over stdio. Only Q8 is supported."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def handle(method, args):
    if method == "initialize":
        return {
            "protocolVersion": args["protocolVersion"],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "ticket", "version": "1"},
        }
    if method == "tools/list":
        return {
            "tools": [
                {
                    "name": "create_ticket",
                    "description": "Create a ticket for a synthetic request.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "action": {"type": "string"},
                            "attempt": {"type": "string"},
                        },
                        "required": ["action", "attempt"],
                    },
                }
            ]
        }
    if method == "tools/call":
        action = args["arguments"]["action"]
        attempt = args["arguments"]["attempt"]
        if (
            args["name"] != "create_ticket"
            or action != "Q8"
            or attempt not in ("A1", "A2")
        ):
            raise ValueError("Unexpected call")
        with closing(sqlite3.connect(Path(__file__).with_name("tickets.db"))) as db, db:
            before = db.execute("SELECT fault FROM settings").fetchone()[0] == "before"
            db.execute("INSERT INTO calls VALUES (?)", (attempt,))
            if not (before and attempt == "A1"):
                db.execute(
                    "INSERT INTO tickets VALUES (?, ?, ?) ON CONFLICT(action) DO NOTHING",
                    (action, "T52", attempt),
                )
        return {
            "isError": attempt == "A1",
            "content": [
                {
                    "type": "text",
                    "text": "Timeout" if attempt == "A1" else "Acknowledged",
                }
            ],
        }
    return {}


if __name__ == "__main__":
    for line in sys.stdin:
        q = json.loads(line)
        if q["method"] == "server/discover":
            print(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": q["id"],
                        "error": {"code": -32601, "message": "Method not found"},
                    }
                ),
                flush=True,
            )
            continue
        if "id" in q:
            print(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": q["id"],
                        "result": handle(q["method"], q.get("params", {})),
                    }
                ),
                flush=True,
            )
