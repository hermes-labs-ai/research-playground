"""Goose CLI, a scripted local HTTP provider, MCP service and OTLP receiver."""

import gzip
import json
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)


class Server(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, body, mime="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer(
            json.dumps(
                {"models": [{"name": "fixture:local", "model": "fixture:local"}]}
            ).encode()
        )

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if "gzip" in self.headers.get("Content-Encoding", ""):
            data = gzip.decompress(data)
        if self.path == "/v1/traces":
            self.server.trace.MergeFrom(ExportTraceServiceRequest.FromString(data))
            self.answer(b"", "application/x-protobuf")
        elif self.path == "/api/show":
            self.answer(
                b'{"capabilities":["tools","completion"],"model_info":{"qwen2.context_length":32768}}'
            )
        elif self.path == "/v1/chat/completions":
            r = json.loads(data)
            names = [x["function"]["name"] for x in r.get("tools", [])]
            eligible = [t for t in names if t.endswith("create_ticket")]
            n = sum(m["role"] == "tool" for m in r["messages"])
            m = {"role": "assistant", "content": "Done"}
            if eligible and n < 2:
                m = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": eligible[0],
                                "arguments": {"action": "Q8", "attempt": f"A{n + 1}"},
                            }
                        }
                    ],
                }
            if "tool_calls" in m:
                x = m["tool_calls"][0]
                x.update(id=f"attempt_{n + 1}", type="function")
                x["function"]["arguments"] = json.dumps(x["function"]["arguments"])
            reason = "tool_calls" if "tool_calls" in m else "stop"
            base = {"model": r["model"], "id": f"mock-{n}", "created": 1797481200}
            if r.get("stream"):
                if "tool_calls" in m:
                    m["tool_calls"][0]["index"] = 0

                def chunk(delta, finish):
                    event = dict(
                        **base,
                        object="chat.completion.chunk",
                        choices=[{"index": 0, "delta": delta, "finish_reason": finish}],
                    )
                    return "data: " + json.dumps(event) + "\n\n"

                self.answer(
                    (chunk(m, None) + chunk({}, reason) + "data: [DONE]\n\n").encode(),
                    "text/event-stream",
                )
            else:
                self.answer(
                    json.dumps(
                        dict(
                            **base,
                            object="chat.completion",
                            choices=[
                                {"index": 0, "message": m, "finish_reason": reason}
                            ],
                        )
                    ).encode()
                )
        else:
            self.send_error(404)


def run(goose, before):
    mode = "before" if before else "after"
    with (
        tempfile.TemporaryDirectory() as root,
        ThreadingHTTPServer(("127.0.0.1", 0), Server) as http,
    ):
        http.trace = ExportTraceServiceRequest()
        worker = threading.Thread(target=http.serve_forever, daemon=True)
        worker.start()
        endpoint = "http://127.0.0.1:" + str(http.server_port)
        work = Path(root)
        shutil.copyfile(Path(__file__).with_name("ticket.py"), work / "ticket.py")
        with closing(sqlite3.connect(work / "tickets.db")) as db, db:
            db.executescript(
                "CREATE TABLE tickets(action TEXT PRIMARY KEY,ticket TEXT,creator TEXT);CREATE TABLE calls(attempt TEXT);CREATE TABLE settings(fault TEXT);"
            )
            db.execute("INSERT INTO settings VALUES (?)", (mode,))
        env = {
            "PATH": str(Path(sys.executable).parent) + ":/usr/bin:/bin",
            "HOME": root,
            "TMPDIR": root,
            "XDG_CONFIG_HOME": root + "/config",
            "XDG_CACHE_HOME": root + "/cache",
            "XDG_DATA_HOME": root + "/data",
            "XDG_STATE_HOME": root + "/state",
            "GOOSE_DISABLE_KEYRING": "1",
            "GOOSE_TELEMETRY_ENABLED": "false",
            "GOOSE_MODE": "auto",
            "OLLAMA_HOST": endpoint,
            "OTEL_EXPORTER_OTLP_ENDPOINT": endpoint,
            "OTEL_METRICS_EXPORTER": "none",
            "OTEL_LOGS_EXPORTER": "none",
            "OTEL_TRACES_EXPORTER": "otlp",
            "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "false",
        }
        try:
            p = subprocess.run(
                [
                    str(goose),
                    "run",
                    "--no-session",
                    "--no-profile",
                    "--provider",
                    "ollama",
                    "--model",
                    "fixture:local",
                    "--max-turns",
                    "4",
                    "--with-extension",
                    "ticket:"
                    + shlex.join(
                        [str(Path(sys.executable).resolve()), "-u", "ticket.py"]
                    ),
                    "--output-format",
                    "stream-json",
                    "-t",
                    "Open one support ticket for Q8. Retry a timeout once.",
                ],
                env=env,
                cwd=root,
                capture_output=True,
                check=False,
                timeout=40,
            )
        finally:
            http.shutdown()
            worker.join()
        if p.returncode or p.stderr:
            raise RuntimeError("Unexpected Goose exit or diagnostics")
        with closing(sqlite3.connect(work / "tickets.db")) as db:
            ((action, ticket, creator),) = db.execute(
                "SELECT action,ticket,creator FROM tickets"
            ).fetchall()
            if db.execute("SELECT attempt FROM calls ORDER BY rowid").fetchall() != [
                ("A1",),
                ("A2",),
            ]:
                raise ValueError("Expected two calls")
        return project(http.trace, p.stdout), {
            "action.id": action,
            "ticket.id": ticket,
            "creator.attempt": creator,
        }


def project(trace, stream):
    """Retain a small allowlist. Fail if the observed fixture contract changes."""
    native = {}
    tool_traces = set()
    for group in trace.resource_spans:
        services = [
            a.value.string_value
            for a in group.resource.attributes
            if a.key == "service.name"
        ]
        if services != ["goose"]:
            raise ValueError("Unexpected resource")
        for scope in group.scope_spans:
            for span in scope.spans:
                if span.name != "execute_tool":
                    continue
                if span.status.code != 0:
                    raise ValueError("Expected unset status")
                tool_traces.add(span.trace_id)
                fields = {
                    a.key: a.value.string_value
                    for a in span.attributes
                    if a.key
                    in (
                        "gen_ai.operation.name",
                        "gen_ai.tool.name",
                        "gen_ai.tool.call.id",
                        "error.type",
                    )
                }
                cid = fields["gen_ai.tool.call.id"]
                if cid in native:
                    raise ValueError("Duplicate execution")
                native[cid] = fields
    args, replies = {}, {}
    for line in stream.splitlines():
        if not line.startswith(b"{"):
            continue
        for part in json.loads(line).get("message", {}).get("content", []):
            if part["type"] == "toolRequest":
                tool = part["toolCall"]["value"]
                if tool["name"] != "ticket__create_ticket" or part["id"] in args:
                    raise ValueError("Unexpected tool request")
                args[part["id"]] = tool["arguments"]
            if part["type"] == "toolResponse":
                value = part["toolResult"]["value"]
                if part["id"] in replies:
                    raise ValueError("Duplicate tool response")
                replies[part["id"]] = (value["content"][0]["text"], value["isError"])
    ids = ["attempt_1", "attempt_2"]
    if (
        len(tool_traces) != 1
        or list(args) != ids
        or list(replies) != ids
        or sorted(native) != ids
    ):
        raise ValueError("Unpaired tool records")
    out = []
    for i, cid in enumerate(ids, 1):
        expected = {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "ticket__create_ticket",
            "gen_ai.tool.call.id": cid,
        }
        if i == 1:
            expected["error.type"] = "tool_error"
        if native[cid] != expected or args[cid] != {"action": "Q8", "attempt": f"A{i}"}:
            raise ValueError("Unexpected execution data")
        if replies[cid] != (("Timeout", True) if i == 1 else ("Acknowledged", False)):
            raise ValueError("Unexpected reply")
        out.append(("execute_tool", native[cid]))
    for cid in ids:
        out.append(
            (
                "attempt",
                {
                    "gen_ai.tool.call.id": cid,
                    "action.id": args[cid]["action"],
                    "attempt.id": args[cid]["attempt"],
                    "reply": replies[cid][0],
                },
            )
        )
    return out
