"""Trim one chat history in two Semantic Kernel releases. Run: python3 replay.py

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

BEFORE = "semantic-kernel==1.41.0"  # last release without the fix
AFTER = "semantic-kernel==1.41.1"  # first release with the fix
KEEP = 3

# Runs inside each environment, against the installed package.
PROBE = '''
import asyncio, hashlib, inspect, json, re
from importlib.metadata import distributions, version
from semantic_kernel.contents import ChatHistoryTruncationReducer

INSTRUCTION = "Reply only in JSON."
history = ChatHistoryTruncationReducer(target_count=3, threshold_count=0)
history.add_system_message(INSTRUCTION)
for turn in range(1, 5):
    history.add_user_message(f"Question {turn}")
    history.add_assistant_message(f"Answer {turn}")
assert len(history.messages) == 9
asyncio.run(history.reduce())

source = inspect.getsourcefile(ChatHistoryTruncationReducer)
with open(source, "rb") as file:
    digest = hashlib.sha256(file.read()).hexdigest()
packages = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in distributions()}
packages.pop("semantic-kernel")
print(json.dumps({
    "version": version("semantic-kernel"),
    "roles": [message.role.value for message in history.messages],
    "instruction_kept": any(message.content == INSTRUCTION for message in history.messages),
    "file": source,
    "sha256": digest,
    "packages": packages,
}))
'''


class CannotRun(Exception):
    """The comparison stopped before there was a result to judge."""


def outcome(result):
    """Classify one trimmed history as 'lost', 'kept' or 'unexpected'."""
    roles = result["roles"]
    if len(roles) != KEEP:  # a skipped trim must not look like a pass
        return "unexpected"
    if roles[0] == "system" and result["instruction_kept"]:
        return "kept"
    if "system" not in roles and not result["instruction_kept"]:
        return "lost"
    return "unexpected"


def judge(before, after):
    """Return the exit code: 0 only if 'before' lost the message and 'after' kept it."""
    return 0 if (outcome(before), outcome(after)) == ("lost", "kept") else 1


def run(command, problem):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False)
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
    output = run([python, "-I", "-c", PROBE], f"The probe did not run on {requirement}")
    return json.loads(output.splitlines()[-1])


def report(result):
    kept = "kept" if result["instruction_kept"] else "gone"
    print(f"\nsemantic-kernel {result['version']}  {', '.join(result['roles'])}")
    print(f"  opening instruction: {kept}")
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
    print(f"{'REPRODUCED' if code == 0 else 'NOT REPRODUCED'}: system message "
          f"{outcome(before)} in {before['version']}, {outcome(after)} in {after['version']}.")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", metavar="VERSION", default=BEFORE.split("==")[1])
    parser.add_argument("--after", metavar="VERSION", default=AFTER.split("==")[1])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep both environments here (default: a temporary directory)")
    args = parser.parse_args()
    before, after = f"semantic-kernel=={args.before}", f"semantic-kernel=={args.after}"
    try:
        if not (3, 10) <= sys.version_info[:2] <= (3, 13):
            raise CannotRun(f"This replay needs Python 3.10 to 3.13. This is {sys.version.split()[0]}")
        if args.workdir:
            return compare(before, after, args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="system-prompt-truncation-") as temporary:
            return compare(before, after, Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the comparison. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
