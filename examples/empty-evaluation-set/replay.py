"""Score an empty evaluation set in two DSPy releases. Run: python3 replay.py

Installs each release from PyPI in its own virtual environment, then runs the
same probe in both. No model is called and no API key is read.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BEFORE = "dspy==3.3.1"  # last stable release without the fix
AFTER = "dspy==3.4.0"  # first stable release with the fix

# Runs inside each environment, against the installed package.
PROBE = '''
import hashlib, inspect, json, os, re, traceback
from importlib.metadata import distributions, version
import dspy

class FixedAnswer(dspy.Module):
    calls = 0
    def forward(self, question):
        FixedAnswer.calls += 1
        return dspy.Prediction(answer="4")

def exact_match(example, prediction, trace=None):
    return example.answer == prediction.answer

def evaluate(examples):
    evaluator = dspy.Evaluate(devset=examples, metric=exact_match, num_threads=1, display_progress=False)
    return evaluator(FixedAnswer()).score

examples = [dspy.Example(question="What is 2 + 2?", answer="4", topic="math").with_inputs("question")]
control_score = evaluate(examples)
control_calls = FixedAnswer.calls

no_match = [example for example in examples if example.topic == "history"]
assert no_match == []
source = inspect.getsourcefile(dspy.Evaluate)
empty = {"score": None, "error": None, "message": None, "raised_file": None, "raised_line": None}
try:
    empty["score"] = evaluate(no_match)
except Exception as error:
    frame = traceback.extract_tb(error.__traceback__)[-1]
    empty.update(error=type(error).__name__, message=" ".join(str(error).split()),
                 raised_file=os.path.realpath(frame.filename), raised_line=frame.lineno)

with open(source, "rb") as file:
    digest = hashlib.sha256(file.read()).hexdigest()
packages = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in distributions()}
packages.pop("dspy")
print(json.dumps({
    "version": version("dspy"),
    "control_score": control_score,
    "control_calls": control_calls,
    "empty_calls": FixedAnswer.calls - control_calls,
    **empty,
    "file": os.path.realpath(source),
    "sha256": digest,
    "packages": packages,
}))
'''


class CannotRun(Exception):
    """The comparison stopped before there was a result to judge."""


def outcome(result):
    """Classify one release as 'division error', 'names the devset' or 'unexpected result'."""
    if result["control_score"] != 100.0 or result["control_calls"] != 1:
        return "unexpected result"  # a broken setup must not be blamed on the empty set
    if result["empty_calls"] != 0 or result["raised_file"] != result["file"]:
        return "unexpected result"
    if result["error"] == "ZeroDivisionError":
        return "division error"
    if result["error"] == "ValueError" and "devset" in result["message"]:
        return "names the devset"
    return "unexpected result"


def judge(before, after):
    """Return the exit code: 0 only if 'before' divided by zero and 'after' named the devset."""
    return 0 if (outcome(before), outcome(after)) == ("division error", "names the devset") else 1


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
    # DSPy creates a cache folder on import. Keep it out of the home directory.
    cache = {**os.environ, "DSPY_CACHEDIR": str(env.parent / f"{env.name}-dspy-cache")}
    output = run([python, "-I", "-c", PROBE], f"The probe did not run on {requirement}", env=cache)
    return json.loads(output.splitlines()[-1])


def report(result):
    if result["error"]:
        ending = f"{result['error']}: {result['message']}"
        raised = f"{Path(result['raised_file']).name}, line {result['raised_line']}"
    else:
        ending, raised = f"returned a score of {result['score']}", "nothing raised"
    print(f"\ndspy {result['version']}  {ending}")
    print(f"  one example: score {result['control_score']}")
    print(f"  raised in:   {raised}")
    print(f"  file:   {result['file']}")
    print(f"  sha256: {result['sha256']}")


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
    print(f"{'REPRODUCED' if code == 0 else 'NOT REPRODUCED'}: empty evaluation set, "
          f"{outcome(before)} in {before['version']}, {outcome(after)} in {after['version']}.")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", metavar="VERSION", default=BEFORE.split("==")[1])
    parser.add_argument("--after", metavar="VERSION", default=AFTER.split("==")[1])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep both environments here (default: a temporary directory)")
    args = parser.parse_args()
    before, after = f"dspy=={args.before}", f"dspy=={args.after}"
    try:
        if not (3, 10) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.10 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return compare(before, after, args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="empty-evaluation-set-") as temporary:
            return compare(before, after, Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the comparison. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
