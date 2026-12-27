"""Score the same six answers in two Inspect AI releases. Run: python3 replay.py

Installs each release from PyPI in its own virtual environment, then runs the
same evaluations in both. A mock model that ships with Inspect AI gives the
answers. No real model is called and no API key is read.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BEFORE = "inspect-ai==0.3.297"  # last release without the fix
AFTER = "inspect-ai==0.3.298"  # first release with the fix

# Target, answer, score expected before the fix, score expected after it.
# C is correct and I is incorrect.
ROWS = (
    ("1234567", "1234599", "C", "I"),
    ("100001", "100002", "C", "I"),
    ("20261227", "20261231", "C", "I"),
    ("42", "43", "I", "I"),  # control: a wrong answer both releases catch
    ("1234567", "1234567", "C", "C"),  # control: the right answer
    ("1234.567", "1234.599", "C", "C"),  # still accepted after the fix
)

# Runs inside each environment, against the installed package.
PROBE = '''
import hashlib, json, re, sys
from importlib.metadata import distributions, version
from inspect_ai import Task, eval
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput, get_model
from inspect_ai.scorer import _common, match

rows = []
for target, answer in json.loads(sys.argv[1]):
    reply = ModelOutput.from_content("mockllm", f"ANSWER: {answer}")
    task = Task(dataset=[Sample(input="Reply with a number.", target=target)], scorer=match(numeric=True))
    log = eval(task, model=get_model("mockllm/model", custom_outputs=[reply]), display="none", log_dir="logs")[0]
    if log.status != "success":
        sys.exit(f"the evaluation for target {target} ended with status {log.status}")
    rows.append({
        "target": target,
        "answer": answer,
        "score": log.samples[0].scores["match"].value,
        "accuracy": log.results.scores[0].metrics["accuracy"].value,
    })

with open(_common.__file__, "rb") as file:
    digest = hashlib.sha256(file.read()).hexdigest()
packages = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in distributions()}
packages.pop("inspect-ai")
print(json.dumps({
    "version": version("inspect-ai"),
    "rows": rows,
    "file": _common.__file__,
    "sha256": digest,
    "packages": packages,
}))
'''


class CannotRun(Exception):
    """The comparison stopped before there was a result to judge."""


def expected(side):
    """Return the rows a release should give: side 0 is before the fix, side 1 is after."""
    return [
        {"target": target, "answer": answer, "score": scores[side],
         "accuracy": 1.0 if scores[side] == "C" else 0.0}
        for target, answer, *scores in ROWS
    ]


def judge(before, after):
    """Return the exit code: 0 only if all six rows match the table on both sides."""
    return 0 if (before["rows"], after["rows"]) == (expected(0), expected(1)) else 1


def probe_environment(environ, home):
    """Pass on only what Python needs to start, so no key, proxy or Inspect setting gets through."""
    needed = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"}
    kept = {name: value for name, value in environ.items() if name.upper() in needed}
    return {**kept, "HOME": str(home), "USERPROFILE": str(home)}


def run(command, problem, **options):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False, **options)
    if done.returncode:
        lines = (done.stderr.strip() or done.stdout.strip() or "no error output").splitlines()
        raise CannotRun(f"{problem}: {lines[-1]}")
    return done.stdout


def observe(requirement, folder):
    """Install one release in a new environment and run the evaluations there."""
    if folder.exists():
        raise CannotRun(f"{folder} already exists. Choose an empty --workdir")
    print(f"Installing {requirement} ...", flush=True)
    env, home = folder / "env", folder / "run"
    run([sys.executable, "-m", "venv", env], "Could not create a virtual environment")
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", requirement],
        f"Could not install {requirement} (is PyPI reachable?)")
    home.mkdir()
    (home / ".env").touch()  # Inspect AI reads the nearest .env file. This one is empty.
    output = run([python, "-I", "-c", PROBE, json.dumps([row[:2] for row in ROWS])],
                 f"The evaluations did not run on {requirement}",
                 env=probe_environment(os.environ, home), cwd=home)
    return json.loads(output.splitlines()[-1])


def report(result):
    print(f"\ninspect-ai {result['version']}")
    print(f"  {'target':>9}  {'answer':>9}  score  accuracy")
    for row in result["rows"]:
        print(f"  {row['target']:>9}  {row['answer']:>9}  {row['score']:<5}  {row['accuracy']}")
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
    if code == 0:
        print(f"REPRODUCED: three wrong whole numbers scored correct in {before['version']} "
              f"and incorrect in {after['version']}.")
    else:
        print(f"NOT REPRODUCED: the scores from {before['version']} and {after['version']} "
              "do not both match the expected table.")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", metavar="VERSION", default=BEFORE.split("==")[1])
    parser.add_argument("--after", metavar="VERSION", default=AFTER.split("==")[1])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep both environments and the logs here (default: a temporary directory)")
    args = parser.parse_args()
    before, after = f"inspect-ai=={args.before}", f"inspect-ai=={args.after}"
    try:
        if not (3, 11) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.11 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return compare(before, after, args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="numeric-match-") as temporary:
            return compare(before, after, Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the comparison. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
