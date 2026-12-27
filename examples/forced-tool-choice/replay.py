"""Record one LangChain request in two langchain-anthropic releases. Run: python3 replay.py

Installs each release from PyPI in its own virtual environment, then runs the
same probe in both. The requests go to a recording server on this computer. No
model is called and no API key is read.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BEFORE = "langchain-anthropic==1.3.4"  # last release without the fix
AFTER = "langchain-anthropic==1.3.5"  # first release with the fix
TOOL = "look_up"

# Runs inside each environment, against the installed package.
PROBE = '''
import hashlib, inspect, json, re, threading, warnings
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import distributions, version
from langchain_anthropic import ChatAnthropic

received = []
REPLY = json.dumps({
    "id": "msg_local", "type": "message", "role": "assistant", "model": "claude-haiku-4-5",
    "content": [{"type": "text", "text": "Fixed local reply."}],
    "stop_reason": "end_turn", "stop_sequence": None,
    "usage": {"input_tokens": 1, "output_tokens": 1},
}).encode()


class Recorder(BaseHTTPRequestHandler):
    """Keep each request body and always send the same reply. It checks nothing."""

    def do_POST(self):
        received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(REPLY)))
        self.end_headers()
        self.wfile.write(REPLY)

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Recorder)
threading.Thread(target=server.serve_forever, daemon=True).start()

tool = {
    "name": "look_up",
    "description": "Look up a word.",
    "input_schema": {"type": "object", "properties": {"word": {"type": "string"}}},
}
model = ChatAnthropic(
    model="claude-haiku-4-5",
    max_tokens=4096,
    thinking={"type": "enabled", "budget_tokens": 1024},
    api_key="placeholder",
    base_url=f"http://127.0.0.1:{server.server_port}",
    max_retries=0,
    timeout=30,
)


def send(choice):
    """Return the body the server received and any warning about tool_choice."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model.bind_tools([tool], tool_choice=choice).invoke("Look up the word replay.")
    return received.pop(), [str(w.message) for w in caught if "tool_choice" in str(w.message)]


forced, forced_warnings = send("any")
auto, _ = send("auto")
assert not received
server.shutdown()

source = inspect.getsourcefile(ChatAnthropic)
with open(source, "rb") as file:
    digest = hashlib.sha256(file.read()).hexdigest()
packages = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in distributions()}
packages.pop("langchain-anthropic")
print(json.dumps({
    "version": version("langchain-anthropic"),
    "forced": forced,
    "auto": auto,
    "warnings": forced_warnings,
    "file": source,
    "sha256": digest,
    "packages": packages,
}))
'''


class CannotRun(Exception):
    """The comparison stopped before there was a result to judge."""


def setting(body, name):
    """Read the type of 'thinking' or 'tool_choice' from one recorded request."""
    return body[name]["type"] if name in body else "(not sent)"


def outcome(result):
    """Classify the forced request as 'sent', 'left out' or 'unexpected'."""
    forced, auto = result["forced"], result["auto"]
    for body in (forced, auto):
        if setting(body, "thinking") != "enabled" or [t["name"] for t in body.get("tools", [])] != [TOOL]:
            return "unexpected"
    if setting(auto, "tool_choice") != "auto":  # the recorder must be able to see a choice
        return "unexpected"
    choice, warned = setting(forced, "tool_choice"), bool(result["warnings"])
    if choice == "any" and not warned:
        return "sent"
    if choice == "(not sent)" and warned:
        return "left out"
    return "unexpected"


def judge(before, after):
    """Return the exit code: 0 only if 'before' sent the forced choice and 'after' left it out."""
    return 0 if (outcome(before), outcome(after)) == ("sent", "left out") else 1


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


def observe(requirement, env):
    """Install one release in a new environment and run the probe there."""
    if env.exists():
        raise CannotRun(f"{env} already exists. Choose an empty --workdir")
    print(f"Installing {requirement} ...", flush=True)
    run([sys.executable, "-m", "venv", env], "Could not create a virtual environment")
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", requirement],
        f"Could not install {requirement} (is PyPI reachable?)")
    output = run([python, "-I", "-c", PROBE], f"The probe did not run on {requirement}",
                 probe_environment(os.environ))
    return json.loads(output.splitlines()[-1])


def report(result):
    print(f"\nlangchain-anthropic {result['version']}")
    for name in ("forced", "auto"):
        body = result[name]
        print(f"  {name + ':':<8} thinking={setting(body, 'thinking')}  tool_choice={setting(body, 'tool_choice')}")
    print(f"  warning: {' '.join(result['warnings']) or 'none'}")
    print(f"  file:    {result['file']}")
    print(f"  sha256:  {result['sha256']}")


def compare(before_requirement, after_requirement, workdir):
    before = observe(before_requirement, workdir / "before")
    after = observe(after_requirement, workdir / "after")
    report(before)
    report(after)

    names = before["packages"].keys() | after["packages"].keys()
    differ = sorted(n for n in names if before["packages"].get(n) != after["packages"].get(n))
    print("\nOther installed packages: " + (
        "different (" + ", ".join(differ) + ")" if differ else f"identical ({len(names)})"))

    code = judge(before, after)
    print(f"{'REPRODUCED' if code == 0 else 'NOT REPRODUCED'}: forced tool_choice with thinking "
          f"{outcome(before)} in {before['version']}, {outcome(after)} in {after['version']}.")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", metavar="VERSION", default=BEFORE.split("==")[1])
    parser.add_argument("--after", metavar="VERSION", default=AFTER.split("==")[1])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep both environments here (default: a temporary directory)")
    args = parser.parse_args()
    before, after = f"langchain-anthropic=={args.before}", f"langchain-anthropic=={args.after}"
    try:
        if not (3, 10) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.10 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return compare(before, after, args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="forced-tool-choice-") as temporary:
            return compare(before, after, Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the comparison. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
