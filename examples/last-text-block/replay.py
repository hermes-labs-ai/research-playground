"""Parse five fixed Claude replies in two langchain-anthropic releases. Run: python3 replay.py

Installs each release from PyPI in its own virtual environment, then runs the
same probe in both. The replies come from a server on this computer. No model is
called and no API key is read.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BEFORE = "1.9.2"  # last release before the change
AFTER = "1.9.3"  # first release with it
CORE = "langchain-core==1.9.7"  # the same in both environments

DRAFT = {"approved": True, "amount": 900}
FINAL = {"approved": False, "amount": 0}
DISCARDED = "raised OutputParserException"

# Each reply: a label, then what the older and the newer release should do with it.
EXPECTED = {
    "final": ("final answer only", FINAL, FINAL),
    "draft_final": ("draft, then final answer", DRAFT, FINAL),
    "draft_failed": ("draft, schema_enforcement_failed", DRAFT, DISCARDED),
    "tool": ("tool call", DRAFT, DRAFT),
    "tool_failed": ("tool call, schema_enforcement_failed", DRAFT, DISCARDED),
}

# Runs inside each environment, against the installed packages.
PROBE = '''
import hashlib, inspect, json, re, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import distributions, version
from pydantic import BaseModel
from langchain_anthropic import ChatAnthropic, chat_models, output_parsers

DRAFT, FINAL = json.loads(sys.argv[1]), json.loads(sys.argv[2])
reply, served = {}, []


class Refund(BaseModel):
    """The refund decision."""
    approved: bool
    amount: int


class FixedReply(BaseHTTPRequestHandler):
    """Send the current reply, whatever was asked."""

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        served.append(self.path)
        body = json.dumps({
            "id": "msg_local", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}, **reply,
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), FixedReply)
threading.Thread(target=server.serve_forever, daemon=True).start()
model = ChatAnthropic(
    model="claude-opus-5-6",
    max_tokens=4096,
    api_key="placeholder",
    base_url=f"http://127.0.0.1:{server.server_port}",
    max_retries=0,
    timeout=30,
)
as_json = model.with_structured_output(Refund, method="json_schema")
as_tool = model.with_structured_output(Refund)  # the default method


def text(value):
    return {"type": "text", "text": json.dumps(value)}


def parse(chain, stop_reason, *content):
    """Return what the caller gets for one reply: the object's fields or the exception."""
    reply.update(content=list(content), stop_reason=stop_reason)
    try:
        result = chain.invoke("Should this refund be approved?")
    except Exception as error:
        return {"error": type(error).__name__, "message": str(error)}
    if not isinstance(result, Refund):
        return {"error": "no Refund object", "message": repr(result)}
    return {"value": result.model_dump()}


call = {"type": "tool_use", "id": "toolu_local", "name": "Refund", "input": DRAFT}
rows = {
    "final": parse(as_json, "end_turn", text(FINAL)),
    "draft_final": parse(as_json, "end_turn", text(DRAFT), text(FINAL)),
    "draft_failed": parse(as_json, "schema_enforcement_failed", text(DRAFT)),
    "tool": parse(as_tool, "tool_use", call),
    "tool_failed": parse(as_tool, "schema_enforcement_failed", call),
}
server.shutdown()
if len(served) != len(rows):
    sys.exit(f"the local server got {len(served)} of {len(rows)} requests")

files = []
for module in (chat_models, output_parsers):
    source = inspect.getsourcefile(module)
    with open(source, "rb") as file:
        files.append([source, hashlib.sha256(file.read()).hexdigest()])
packages = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in distributions()}
packages.pop("langchain-anthropic")
print(json.dumps({"version": version("langchain-anthropic"), "rows": rows, "files": files, "packages": packages}))
'''


class CannotRun(Exception):
    """The comparison stopped before there was a result to judge."""


def outcome(row):
    """Return the parsed fields, DISCARDED for the expected exception, or a description of anything else."""
    if row is None:
        return "missing"
    if "value" in row:
        return row["value"]
    # Other parsing problems raise the same class, so the message must name the stop reason.
    if row["error"] == "OutputParserException" and "schema_enforcement_failed" in row["message"]:
        return DISCARDED
    return f"unexpected {row['error']}: {' '.join(row['message'].split())[:120]}"


def differences(before, after):
    """List every reply that either release did not handle as expected."""
    found = []
    for name, (label, *expected) in EXPECTED.items():
        for result, wanted in zip((before, after), expected):
            if outcome(result["rows"].get(name)) != wanted:
                found.append(f"{result['version']} on '{label}'")
    return found


def probe_environment(environ):
    """Copy the environment without settings that could redirect the requests or trace them."""
    kept = {
        name: value for name, value in environ.items()
        if not name.upper().startswith(("ANTHROPIC_", "LANGSMITH_", "LANGCHAIN_"))
        and not name.upper().endswith("_PROXY")
    }
    kept["NO_PROXY"] = "127.0.0.1"  # also bypasses a proxy set in the system settings
    return kept


def run(command, problem, env=None):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False, env=env)
    if done.returncode:
        lines = (done.stderr.strip() or done.stdout.strip() or "no error output").splitlines()
        raise CannotRun(f"{problem}: {lines[-1]}")
    return done.stdout


def observe(version, env):
    """Install one release in a new environment and run the probe there."""
    requirement = f"langchain-anthropic=={version}"
    if env.exists():
        raise CannotRun(f"{env} already exists. Choose an empty --workdir")
    print(f"Installing {requirement} ...", flush=True)
    run([sys.executable, "-m", "venv", env], "Could not create a virtual environment")
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", requirement, CORE],
        f"Could not install {requirement} (is PyPI reachable?)")
    output = run([python, "-I", "-c", PROBE, json.dumps(DRAFT), json.dumps(FINAL)],
                 f"The probe did not run on {requirement}", probe_environment(os.environ))
    return json.loads(output.splitlines()[-1])


def describe(result):
    if isinstance(result, dict):
        return ", ".join(f"{name}={value}" for name, value in result.items())
    return result


def report(result):
    print(f"\nlangchain-anthropic {result['version']}")
    for name, (label, *_) in EXPECTED.items():
        print(f"  {label + ':':<38} {describe(outcome(result['rows'].get(name)))}")
    for path, digest in result["files"]:
        print(f"  file:   {path}")
        print(f"  sha256: {digest}")


def compare(before_version, after_version, workdir):
    before = observe(before_version, workdir / "before")
    after = observe(after_version, workdir / "after")
    report(before)
    report(after)

    names = before["packages"].keys() | after["packages"].keys()
    differ = sorted(n for n in names if before["packages"].get(n) != after["packages"].get(n))
    print("\nOther installed packages: " + (
        "different (" + ", ".join(differ) + ")" if differ else f"identical ({len(names)})"))

    found = differences(before, after)
    if found:
        print("NOT REPRODUCED: not the published result for " + "; ".join(found) + ".")
        return 1
    print(f"REPRODUCED: {before['version']} returns the draft, {after['version']} returns the final answer "
          "and rejects the replies marked for discard.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", metavar="VERSION", default=BEFORE)
    parser.add_argument("--after", metavar="VERSION", default=AFTER)
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep both environments here (default: a temporary directory)")
    args = parser.parse_args()
    try:
        if not (3, 11) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.11 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return compare(args.before, args.after, args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="last-text-block-") as temporary:
            return compare(args.before, args.after, Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the comparison. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
