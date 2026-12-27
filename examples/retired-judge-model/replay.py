"""See what Ragas does when its default judge model is retired. Run: python3 replay.py

Installs one Ragas release from PyPI in its own virtual environment and points it
at a small local server that stands in for the model provider. No model is called
and no API key is read.
"""

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RAGAS = "0.4.4"  # latest release on 27 December 2026
DEFAULT_JUDGE = "gpt-4o-mini"  # what evaluate() asks for when no judge is given
NAMED_JUDGE = "gpt-6-luna"  # the replacement OpenAI lists for it
ROWS = 2

# Runs inside the environment, against the installed package.
PROBE = '''
import asyncio, contextlib, hashlib, http.server, inspect, io, json, logging, os, sys, threading, warnings
from importlib.metadata import version

RETIRED, DEFAULT_JUDGE, NAMED_JUDGE, ROWS = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
retired, requested, outside = set(), [], []

def refuse_outside_connections(event, args):
    if event == "socket.connect" and isinstance(args[1], tuple) and args[1][0] not in ("127.0.0.1", "::1"):
        outside.append(str(args[1][0]))
        raise OSError("this replay only connects to this computer")
sys.addaudithook(refuse_outside_connections)

class Provider(http.server.BaseHTTPRequestHandler):
    """Refuses a retired model with a 404. For any other model, supports every statement."""
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        model = body["model"]
        requested.append(model)
        if model in retired:
            status, reply = 404, {"error": {"message": f"local stand-in: model {model} not found",
                "type": "invalid_request_error", "param": None, "code": "model_not_found"}}
        else:
            text = "Paris is in France."
            # Faithfulness asks twice: list the statements, then give each one a verdict.
            asks_verdict = "verdict" in json.dumps(body)
            answer = {"statements": [{"statement": text, "reason": "stated", "verdict": 1}] if asks_verdict else [text]}
            status, reply = 200, {"id": "local", "object": "chat.completion", "created": 0, "model": model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": json.dumps(answer)}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *args):
        pass

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Provider)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.environ["OPENAI_BASE_URL"] = f"http://127.0.0.1:{server.server_port}/v1"
os.environ["OPENAI_API_KEY"] = "not-a-key"

warnings.simplefilter("ignore")  # evaluate() and the older metrics announce their deprecation
from openai import AsyncOpenAI, OpenAI
from ragas import Dataset, EvaluationDataset, evaluate, experiment
from ragas.llms import llm_factory
from ragas.metrics import Faithfulness as OlderFaithfulness
from ragas.metrics.collections import Faithfulness

class CountErrors(logging.Handler):
    counts = {}
    def emit(self, record):
        package = record.name.split(".")[0]
        if record.levelno >= logging.ERROR and package in ("ragas", "instructor"):
            self.counts[package] = self.counts.get(package, 0) + 1
logging.getLogger().addHandler(CountErrors())

row = {"user_input": "Where is Paris?", "response": "Paris is in France.",
       "retrieved_contexts": ["Paris is in France."]}

def older(**options):
    result = evaluate(EvaluationDataset.from_list([row] * ROWS), metrics=[OlderFaithfulness()],
                      show_progress=False, **options)
    return [scores["faithfulness"] for scores in result.scores]

def current():
    return Faithfulness(llm=llm_factory(DEFAULT_JUDGE, client=AsyncOpenAI()))

def direct():
    return [asyncio.run(current().ascore(**row)).value]

@experiment()
async def score_row(item):
    return {"id": item["id"], "faithfulness": (await current().ascore(**row)).value}

def decorated():
    rows = Dataset(name="rows", backend="inmemory", data=[{"id": n} for n in range(ROWS)])
    return [item["faithfulness"] for item in asyncio.run(score_row.arun(rows, name="run", backend="inmemory"))]

def observe(call, **options):
    requested.clear()
    CountErrors.counts.clear()
    seen = {"scores": None, "error": None, "message": None}
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        try:
            seen["scores"] = call(**options)
        except Exception as error:
            seen.update(error=type(error).__name__, message=" ".join(str(error).split()))
    return {**seen, "models": sorted(set(requested)), "error_logs": dict(CountErrors.counts),
            "warnings_printed": printed.getvalue().count("Warning: Task failed")}

try:
    Faithfulness()
    needs_judge = False
except TypeError:
    needs_judge = True

served = {"evaluate": observe(older), "direct": observe(direct), "experiment": observe(decorated)}
retired.add(RETIRED)
refused = {"evaluate": observe(older), "evaluate_raise": observe(older, raise_exceptions=True),
           "direct": observe(direct), "experiment": observe(decorated)}
named = observe(older, llm=llm_factory(NAMED_JUDGE, client=OpenAI()))

source = inspect.getsourcefile(sys.modules["ragas.evaluation"])
with open(source, "rb") as file:
    digest = hashlib.sha256(file.read()).hexdigest()
print(json.dumps({"version": version("ragas"), "openai": version("openai"), "instructor": version("instructor"),
                  "file": os.path.realpath(source), "sha256": digest, "needs_judge": needs_judge,
                  "served": served, "retired": refused, "named": named, "outside": outside}))
'''


class CannotRun(Exception):
    """The replay stopped before there was a result to judge."""


def scored(seen, model, rows=ROWS):
    """True if every row got the score the stand-in's answers imply, from the expected model."""
    return seen["error"] is None and seen["scores"] == [1.0] * rows and seen["models"] == [model]


def refused(seen):
    """True if the call raised the 404 from the stand-in and nothing else."""
    return seen["error"] is not None and "404" in seen["message"] and seen["models"] == [DEFAULT_JUDGE]


def differences(result):
    """List every way the result differs from the one described in the README."""
    served, retired = result["served"], result["retired"]
    lost, dropped = retired["evaluate"], retired["experiment"]
    checks = {
        "a control did not score every row": scored(served["evaluate"], DEFAULT_JUDGE)
            and scored(served["direct"], DEFAULT_JUDGE, 1) and scored(served["experiment"], DEFAULT_JUDGE),
        "evaluate() did not return nan for every row with one Ragas error log each": lost["error"] is None
            and len(lost["scores"]) == ROWS and all(isinstance(score, float) and math.isnan(score) for score in lost["scores"])
            and lost["error_logs"].get("ragas") == ROWS and lost["models"] == [DEFAULT_JUDGE],
        "evaluate(raise_exceptions=True) did not raise the 404": refused(retired["evaluate_raise"]),
        "the metric called directly did not raise the 404": refused(retired["direct"]),
        "@experiment did not drop every row with one printed warning each": dropped["error"] is None
            and dropped["scores"] == [] and dropped["warnings_printed"] == ROWS
            and dropped["models"] == [DEFAULT_JUDGE],
        "the current metric did not insist on a judge": result["needs_judge"],
        "a judge named explicitly did not score every row": scored(result["named"], NAMED_JUDGE),
        "something tried to connect outside this computer": not result["outside"],
    }
    return [problem for problem, holds in checks.items() if not holds]


def run(command, problem, env=None):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False, env=env)
    if done.returncode:
        lines = (done.stderr.strip() or done.stdout.strip() or "no error output").splitlines()
        raise CannotRun(f"{problem}: {lines[-1]}")
    return done.stdout


def with_temporary_files_in(folder):
    """Keep what pip and Ragas write to the temporary folder inside the work folder."""
    folder.mkdir(parents=True, exist_ok=True)
    return {**os.environ, "TMPDIR": str(folder), "TEMP": str(folder), "TMP": str(folder)}


def clean_environment(env, home):
    """Leave out settings that could reach a real service, and keep Ragas out of the home directory."""
    private = ("OPENAI_", "AZURE_", "HELICONE_", "LANGCHAIN_", "LANGSMITH_", "RAGAS_", "HF_")
    env = {name: value for name, value in env.items() if not name.upper().startswith(private)}
    home.mkdir()
    env.update(HOME=str(home), USERPROFILE=str(home), XDG_DATA_HOME=str(home), XDG_CACHE_HOME=str(home),
               RAGAS_DO_NOT_TRACK="true", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    return env


def observe(requirement, retired, workdir):
    """Install the release in a new environment and run the probe there."""
    env = workdir / "ragas"
    if env.exists():
        raise CannotRun(f"{env} already exists. Choose an empty --workdir")
    print(f"Installing {requirement} ...", flush=True)
    settings = with_temporary_files_in(workdir / "temporary-files")
    run([sys.executable, "-m", "venv", env], "Could not create a virtual environment", env=settings)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", requirement],
        f"Could not install {requirement} (is PyPI reachable?)", env=settings)
    output = run([python, "-I", "-c", PROBE, retired, DEFAULT_JUDGE, NAMED_JUDGE, ROWS],
                 f"The probe did not run on {requirement}", env=clean_environment(settings, env / "home"))
    return json.loads(output.splitlines()[-1])


def describe(seen):
    if seen["error"]:
        return f"raised {seen['error']}: {seen['message']}"
    text = f"returned {seen['scores']}"
    if seen["warnings_printed"]:
        text += f", {seen['warnings_printed']} printed warnings"
    if seen["error_logs"]:
        text += ", error log lines: " + ", ".join(
            f"{count} from {package}" for package, count in sorted(seen["error_logs"].items(), reverse=True))
    return text


def report(result, retired):
    print(f"\nragas {result['version']}  (openai {result['openai']}, instructor {result['instructor']})")
    print(f"  file:   {result['file']}")
    print(f"  sha256: {result['sha256']}")
    print("\nEvery model answers")
    print(f"  evaluate(), no judge given:       {describe(result['served']['evaluate'])}")
    print(f"  model it asked for:               {', '.join(result['served']['evaluate']['models'])}")
    print(f"  metric called directly:           {describe(result['served']['direct'])}")
    print(f"  @experiment:                      {describe(result['served']['experiment'])}")
    print(f"\n{retired} is refused with a 404")
    print(f"  evaluate(), no judge given:       {describe(result['retired']['evaluate'])}")
    print(f"  evaluate(raise_exceptions=True):  {describe(result['retired']['evaluate_raise'])}")
    print(f"  metric called directly:           {describe(result['retired']['direct'])}")
    print(f"  @experiment:                      {describe(result['retired']['experiment'])}")
    print(f"  evaluate(), {NAMED_JUDGE} given:     {describe(result['named'])}")


def replay(version, retired, workdir):
    result = observe(f"ragas=={version}", retired, workdir)
    report(result, retired)
    found = differences(result)
    if found:
        print("\nNOT REPRODUCED: " + "; ".join(found) + ".")
        return 1
    print(f"\nREPRODUCED: with its default judge refused, evaluate() in {result['version']} returns nan for every row, "
          "and @experiment returns no rows.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", metavar="VERSION", default=RAGAS, help="Ragas release to test")
    parser.add_argument("--retired", metavar="MODEL", default=DEFAULT_JUDGE, help="model the local server refuses")
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep the environment here (default: a temporary directory)")
    args = parser.parse_args()
    try:
        if not (3, 9) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.9 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return replay(args.version, args.retired, args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="retired-judge-model-") as temporary:
            return replay(args.version, args.retired, Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the replay. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
