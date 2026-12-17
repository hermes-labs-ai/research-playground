"""Compare the six trusted, default notebook programs with their printed results."""
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
NAMES = ("asymmetric", "canary", "differentia", "horizon", "taxonomy", "telemetry")
RUN = """import json, sys
for number, source in enumerate(json.load(sys.stdin), 1):
    exec(compile(source, f"<code cell {number}>", "exec"))
"""


def sources(path):
    notebook = json.loads(path.read_text(encoding="utf-8"))
    return ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]


def digest(cells):
    # Include order and cell boundaries, exclude saved outputs and notebook metadata.
    return hashlib.sha256(json.dumps(cells, separators=(",", ":")).encode()).hexdigest()


def run(cells):
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-X", "utf8", "-c", RUN],
        input=json.dumps(cells), capture_output=True, encoding="utf-8", timeout=30,
    )
    if result.returncode != 0 or result.stderr:
        raise ValueError(f"execution returned {result.returncode}: {result.stderr.strip()}")
    return result.stdout


def change(cells, seconds):
    """Increase only the total time in the longest gap bin, in memory."""
    old = "177_132_307_861_000"
    if cells[0].count(old) != 1:
        raise ValueError("Check the long-gap bin before running the controls")
    new = f"{int(old) + seconds * 1_000_000:_}"
    return [cells[0].replace(old, new), *cells[1:]]


def compare(label, expected, actual):
    if expected != actual:
        diff = difflib.unified_diff(expected.splitlines(True), actual.splitlines(True),
                                    fromfile="expected", tofile=label, n=1)
        raise ValueError("printed output differs\n" + "".join(diff))


def check(root=HERE):
    notebooks = root.parent / "notebooks"
    pins = json.loads((root / "code-sha256.json").read_text(encoding="utf-8"))
    names = {p.stem for p in notebooks.glob("*.ipynb")}
    if names != set(NAMES) or set(pins) != set(NAMES):
        raise ValueError("Notebook roster differs from the six labs")
    programs = {name: sources(notebooks / f"{name}.ipynb") for name in NAMES}
    for name, cells in programs.items():
        if not cells or digest(cells) != pins[name]:
            raise ValueError(f"{name}: code changed. Inspect the notebook before replay")

    print("Python", sys.version.split()[0])
    for name, cells in programs.items():
        expected = (root / "expected" / f"{name}.txt").read_text(encoding="utf-8")
        compare(name, expected, run(cells))
        print(f"{name}: {len(cells)} code cells, printed output matches")

    cells = programs["telemetry"]
    original = (root / "expected" / "telemetry.txt").read_text(encoding="utf-8")
    compare("plus one second", original, run(change(cells, 1)))
    print("+1 second: same printed output")
    if original.count("55,132.77") != 1:
        raise ValueError("Review the reference total before comparing controls")
    compare("plus one hour", original.replace("55,132.77", "55,133.77"), run(change(cells, 3600)))
    print("+1 hour: only the printed raw total changes, from 55,132.77 to 55,133.77 hours")


if __name__ == "__main__":
    try:
        check()
    except (KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Replay failed: {exc}")
