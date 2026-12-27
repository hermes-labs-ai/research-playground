"""Cut off one streamed reply and see what ChatOpenAI returns. Run: python3 replay.py

Installs one published langchain-openai release in its own virtual environment
and points it at a small server on this computer. The server sends one complete
reply and one that stops halfway. No model is called and no API key is read.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "1.8.11"
CORE = "langchain-core==1.9.7"  # the setting and the error are defined in this package
PARTIAL = "Transfer approved only if the balance"
FULL = PARTIAL + " covers it."
ERROR = "IncompleteStreamError"

# (reply, call, setting): (text the caller received, exception type)
EXPECTED = {
    ("complete", "stream()", "default"): (FULL, None),
    ("complete", "stream()", "on"): (FULL, None),
    ("complete", "invoke()", "default"): (FULL, None),
    ("complete", "invoke()", "on"): (FULL, None),
    ("cut off", "stream()", "default"): (PARTIAL, None),
    ("cut off", "stream()", "on"): (PARTIAL, ERROR),  # the text arrives before the error
    ("cut off", "invoke()", "default"): (PARTIAL, None),
    ("cut off", "invoke()", "on"): ("", ERROR),
}

# Runs inside the environment, against the installed package.
PROBE = '''
import hashlib, inspect, json, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import version
from langchain_openai import ChatOpenAI

server_finishes = sys.argv[1] == "finishes"
requests = []


def chunk(delta, finish_reason=None):
    return "data: " + json.dumps({
        "id": "local", "object": "chat.completion.chunk", "created": 1, "model": "local",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }) + "\\n\\n"


SHORT = chunk({"role": "assistant", "content": "Transfer approved"}) + chunk({"content": " only if the balance"})
END = chunk({}, "stop") + "data: [DONE]\\n\\n"
REPLIES = {
    "complete": SHORT + chunk({"content": " covers it."}) + END,
    "cut off": SHORT + (END if server_finishes else ""),
}


class Server(BaseHTTPRequestHandler):
    """Send the chosen reply, then close the connection normally."""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append((self.path, body.get("stream")))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(REPLIES[reply].encode())

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()


def observe(call, **setting):
    """Return the text the caller received and the type of any exception."""
    if call == "invoke()":
        setting["streaming"] = True  # otherwise invoke() does not ask for a stream
    model = ChatOpenAI(
        model="local", api_key="placeholder", base_url=f"http://127.0.0.1:{server.server_port}/v1",
        use_responses_api=False, max_retries=0, timeout=30, **setting,
    )
    text = ""
    try:
        if call == "stream()":
            for part in model.stream("May I send the transfer?"):
                text += part.content
        else:
            text = model.invoke("May I send the transfer?").content
    except Exception as error:
        return text, type(error).__name__
    return text, None


rows = []
for reply in REPLIES:
    for call in ("stream()", "invoke()"):
        for name, setting in (("default", {}), ("on", {"require_finish_signal": True})):
            rows.append([reply, call, name, *observe(call, **setting)])
server.shutdown()
assert requests == [("/v1/chat/completions", True)] * 8, requests

source = inspect.getsourcefile(ChatOpenAI)
with open(source, "rb") as file:
    digest = hashlib.sha256(file.read()).hexdigest()
print(json.dumps({
    "version": version("langchain-openai"), "core": version("langchain-core"),
    "rows": rows, "file": source, "sha256": digest,
}))
'''


class CannotRun(Exception):
    """The replay stopped before there was a result to judge."""


def judge(rows):
    """Return the exit code: 0 only if all eight rows match the expected table."""
    seen = {(reply, call, setting): (text, error) for reply, call, setting, text, error in rows}
    return 0 if len(rows) == len(EXPECTED) and seen == EXPECTED else 1


def probe_environment(environ):
    """Copy the environment without settings that could redirect the requests or trace them."""
    kept = {
        name: value for name, value in environ.items()
        if not name.upper().startswith(("OPENAI_", "LANGSMITH_", "LANGCHAIN_"))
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


def observe(version, env, server_finishes):
    """Install the release in a new environment and run the probe there."""
    if env.exists():
        raise CannotRun(f"{env} already exists. Choose an empty --workdir")
    requirement = f"langchain-openai=={version}"
    print(f"Installing {requirement} and {CORE} ...", flush=True)
    run([sys.executable, "-m", "venv", env], "Could not create a virtual environment")
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", requirement, CORE],
        f"Could not install {requirement} (is PyPI reachable?)")
    output = run([python, "-I", "-c", PROBE, "finishes" if server_finishes else "stops"],
                 f"The probe did not run on {requirement}", probe_environment(os.environ))
    return json.loads(output.splitlines()[-1])


def describe(text, error):
    if error is None:
        return f'"{text}"'
    return f'"{text}" then {error}' if text else error


def replay(version, workdir, server_finishes):
    result = observe(version, workdir / "env", server_finishes)
    print(f"\nlangchain-openai {result['version']}, langchain-core {result['core']}")
    print(f"  file:   {result['file']}")
    print(f"  sha256: {result['sha256']}")
    if server_finishes:
        print("\nControl: the server also ends the short reply with a finish reason and [DONE].")
    print("\nreply     call      require_finish_signal  what the caller got")
    for reply, call, setting, text, error in result["rows"]:
        print(f"{reply:<9} {call:<9} {'True' if setting == 'on' else 'not set':<22} {describe(text, error)}")

    code = judge(result["rows"])
    print("\nREPRODUCED: the cut-off reply came back as an ordinary answer by default, "
          "and raised an error with the setting on." if code == 0 else
          "\nNOT REPRODUCED: the eight results differ from the published table.")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", metavar="VERSION", default=VERSION, help="langchain-openai release to test")
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep the environment here (default: a temporary directory)")
    parser.add_argument("--server-finishes", action="store_true",
                        help="control: end the short reply properly, so no error may occur")
    args = parser.parse_args()
    try:
        if not (3, 11) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.11 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return replay(args.version, args.workdir.resolve(), args.server_finishes)
        with tempfile.TemporaryDirectory(prefix="unfinished-stream-") as temporary:
            return replay(args.version, Path(temporary).resolve(), args.server_finishes)
    except CannotRun as reason:
        print(f"Could not run the replay. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
