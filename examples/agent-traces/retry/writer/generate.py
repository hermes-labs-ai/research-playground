"""Create redacted OTLP fixtures from two runtimes with independent service reads."""

import base64
import json
import subprocess
import sys
from pathlib import Path

from google.protobuf.json_format import Parse
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)

import goose_run
import inspect_run


def encode(runtime, events):
    resources = []
    for index, (name, attrs) in enumerate(events, 1):
        service = "sqlite-service" if name == "create.receipt" else runtime
        if runtime == "goose" and name == "attempt":
            service = "goose-cli-adapter"

        def fields(items):
            return [
                {"key": k, "value": {"stringValue": v}}
                for k, v in sorted(items.items())
            ]

        start = 1800000000000000000 + 1000 * index
        span = {
            "name": name,
            "spanId": f"{index:016x}",
            "traceId": "1" * 32,
            "startTimeUnixNano": str(start),
            "endTimeUnixNano": str(start + 500),
            "attributes": fields(attrs),
        }
        resources.append(
            {
                "resource": {"attributes": fields({"service.name": service})},
                "scopeSpans": [{"spans": [span]}],
            }
        )
    out = json.dumps({"resourceSpans": resources}, indent=2) + "\n"
    # OTLP JSON uses hex identifiers. The generic protobuf JSON parser expects base64.
    check = json.loads(out)
    for group in check["resourceSpans"]:
        s = group["scopeSpans"][0]["spans"][0]
        for k in ("spanId", "traceId"):
            s[k] = base64.b64encode(bytes.fromhex(s[k])).decode()
    Parse(json.dumps(check), ExportTraceServiceRequest())
    return out


def build(goose, dest):
    if (
        subprocess.check_output([str(goose), "--version"], text=True)
        .strip()
        .split()[-1]
        != "1.63.0"
    ):
        raise ValueError("Use Goose 1.63.0")
    dest.mkdir(exist_ok=True)
    for runtime in ["goose", "inspect"]:
        for label, before in [("before", True), ("after", False)]:
            events, receipt = (
                goose_run.run(goose, before)
                if runtime == "goose"
                else inspect_run.run(before)
            )
            if receipt != {
                "action.id": "Q8",
                "ticket.id": "T52",
                "creator.attempt": "A2" if before else "A1",
            }:
                raise ValueError("Unexpected committed ticket")
            path = dest / f"{runtime}-{label}.json"
            path.write_text(encode(runtime, events + [("create.receipt", receipt)]))


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve(), Path("exports"))
