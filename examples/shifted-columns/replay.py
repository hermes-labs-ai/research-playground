"""Load the same small CSV files with three AI libraries. Run: python3 replay.py

Installs pinned releases from PyPI in temporary environments. The files in
samples/ are synthetic. No model is called and no API key is read.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLEAN, TRAILING, STRAY, NUMBERED = "clean.csv", "trailing-commas.csv", "stray-comma.csv", "numbered.csv"
FIX = {"index_col": False}
# Each setup: its pinned packages, then the ones to name in the report.
SETUPS = {
    "datasets": ("requirements.txt", ["datasets", "pandas", "csv-quality-gate"]),
    "llamaindex": ("requirements-llamaindex.txt", ["llama-index-core", "llama-index-readers-file", "pandas"]),
    "deepeval": ("requirements-deepeval.txt", ["deepeval", "pandas"]),
}

INDEX = "__index_level_0__"
RIGHT = [{"id": "t1", "text": "refund please", "label": "billing"},
         {"id": "t2", "text": "app crashes", "label": "bug"},
         {"id": "t3", "text": "love it", "label": "praise"}]
SHIFTED = [{"id": row["text"], "text": row["label"], "label": None} for row in RIGHT]
# The stray comma splits the first row's text, so its label lands in the right column by chance.
STRAY_SHIFTED = [{"id": "refund please", "text": " today", "label": "billing"}, *SHIFTED[1:]]
STRAY_CUT = [{"id": "t1", "text": "refund please", "label": " today"}, *RIGHT[1:]]


def labelled(rows):
    return [{**row, INDEX: right["id"]} for row, right in zip(rows, RIGHT)]


def lines(rows):
    """What LlamaIndex makes of the rows: one line of text each."""
    return [", ".join("nan" if cell is None else cell for cell in row.values()) for row in rows]


def cases(rows):
    """What DeepEval makes of the rows when asked for id as the input and text as the output."""
    return [{"input": row["id"], "actual_output": row["text"]} for row in rows]


EXPECTED = {
    "datasets": {
        "clean file": RIGHT,
        "trailing commas": labelled(SHIFTED),
        "trailing commas, IDs 1 2 3": SHIFTED,
        "trailing commas, declared features": SHIFTED,
        "clean file + trailing commas, declared features": RIGHT + SHIFTED,
        "stray comma in row 1": labelled(STRAY_SHIFTED),
        "trailing commas, index_col=False": RIGHT,
        "stray comma in row 1, index_col=False": STRAY_CUT,
    },
    "llamaindex": {
        "clean file": lines(RIGHT),
        "trailing commas": lines(SHIFTED),
        "stray comma in row 1": lines(STRAY_SHIFTED),
        "trailing commas, index_col=False": lines(RIGHT),
        "stray comma in row 1, index_col=False": lines(STRAY_CUT),
    },
    "deepeval": {
        "clean file": cases(RIGHT),
        "trailing commas": cases(SHIFTED),
        "stray comma in row 1": cases(STRAY_SHIFTED),
    },
}
# Exit codes. csv-quality-gate returns 2 when it finds rows wider than the header.
CODES = {
    "check.py": {"clean file": 0, "trailing commas": 1, "stray comma in row 1": 1,
                 "trailing commas, index_col=False": 0, "stray comma in row 1, index_col=False": 1},
    "csv-quality-gate structure": {"clean file": 0, "trailing commas": 2, "stray comma in row 1": 2},
}


class CannotRun(Exception):
    """The replay stopped before there was a result to judge."""


def sample(name):
    return str(HERE / "samples" / name)


def probe_datasets():
    from datasets import Features, Value, load_dataset

    declared = {"features": Features({name: Value("string") for name in RIGHT[0]})}

    def load(*names, **options):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as cache:
            return load_dataset("csv", data_files=[sample(name) for name in names], split="train",
                                cache_dir=cache, **options).to_list()

    return dict(zip(EXPECTED["datasets"], (
        load(CLEAN), load(TRAILING), load(NUMBERED), load(TRAILING, **declared), load(CLEAN, TRAILING, **declared),
        load(STRAY), load(TRAILING, **FIX), load(STRAY, **FIX))))


def probe_llamaindex():
    from llama_index.core import SimpleDirectoryReader
    from llama_index.readers.file import PandasCSVReader

    def load(name, extractor=None):
        documents = SimpleDirectoryReader(input_files=[sample(name)], file_extractor=extractor).load_data()
        return "\n".join(document.text for document in documents).splitlines()

    fixed = {".csv": PandasCSVReader(pandas_config=FIX)}
    return dict(zip(EXPECTED["llamaindex"], (
        load(CLEAN), load(TRAILING), load(STRAY), load(TRAILING, fixed), load(STRAY, fixed))))


def probe_deepeval():
    from deepeval.dataset import EvaluationDataset

    def load(name):
        dataset = EvaluationDataset()
        dataset.add_test_cases_from_csv_file(sample(name), input_col_name="id", actual_output_col_name="text")
        return [{"input": case.input, "actual_output": case.actual_output} for case in dataset.test_cases]

    return dict(zip(EXPECTED["deepeval"], (load(CLEAN), load(TRAILING), load(STRAY))))


def exit_codes():
    """Run check.py and csv-quality-gate in the current environment."""
    gate = [Path(sys.executable).with_name("csv-quality-gate"), "structure"]
    check, fix = [sys.executable, "-B", HERE / "check.py"], "--index-col-false"
    commands = {
        "check.py": ([*check, sample(CLEAN)], [*check, sample(TRAILING)], [*check, sample(STRAY)],
                     [*check, sample(TRAILING), fix], [*check, sample(STRAY), fix]),
        "csv-quality-gate structure": [[*gate, sample(name)] for name in (CLEAN, TRAILING, STRAY)],
    }
    codes = {}
    for tool, runs in commands.items():
        for name, command in zip(CODES[tool], runs):
            done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False)
            # A crash also exits with 1, so it must not count as an answer.
            codes.setdefault(tool, {})[name] = "crashed" if "Traceback" in done.stderr else done.returncode
    return codes


def probe(setup):
    """Runs inside one environment and prints JSON on the last line."""
    load = {"datasets": probe_datasets, "llamaindex": probe_llamaindex, "deepeval": probe_deepeval}[setup]
    result = {"versions": {name: version(name) for name in SETUPS[setup][1]}, "rows": load()}
    if setup == "datasets":
        result["codes"] = exit_codes()
    print(json.dumps(result))


def run(command, problem, **options):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False, **options)
    if done.returncode:
        output = (done.stderr.strip() or done.stdout.strip() or "no error output").splitlines()
        raise CannotRun(f"{problem}: {output[-1]}")
    return done.stdout


def observe(setup, folder):
    """Install one setup in a new environment and run its probe there."""
    requirements = SETUPS[setup][0]
    if folder.exists():
        raise CannotRun(f"{folder} already exists. Choose an empty --workdir")
    print(f"Installing {requirements} ...", flush=True)
    run([sys.executable, "-m", "venv", folder], "Could not create a virtual environment")
    python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-deps",
         "-r", HERE / requirements],
        f"Could not install {requirements} (is PyPI reachable?)")
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "HF_HOME": str(folder / "huggingface"),
           "HF_DATASETS_DISABLE_PROGRESS_BARS": "1", "DEEPEVAL_TELEMETRY_OPT_OUT": "YES"}
    output = run([python, "-I", "-B", HERE / "replay.py", "--probe", setup], f"The {setup} probe did not run",
                 env=env, cwd=folder)
    return json.loads(output.splitlines()[-1])


def differences(results):
    """List everything that is not as published."""
    found = []
    for setup, expected in EXPECTED.items():
        found += [f"{setup}: {name}" for name, rows in expected.items() if results[setup]["rows"].get(name) != rows]
    for tool, expected in CODES.items():
        codes = results["datasets"]["codes"].get(tool, {})
        found += [f"{tool}: {name}" for name, code in expected.items() if codes.get(name) != code]
    return found


def describe(row):
    if isinstance(row, dict):
        return "  ".join(f"{name}={cell}" for name, cell in row.items())
    return str(row)


def report(results):
    for result in results.values():
        print("\n" + ", ".join(f"{name} {number}" for name, number in result["versions"].items()))
        for name, rows in result["rows"].items():
            print(f"  {name}")
            for row in rows:
                print(f"      {describe(row)}")
    for tool, codes in results["datasets"]["codes"].items():
        print(f"\nExit codes of {tool}")
        for name, code in codes.items():
            print(f"  {code}  {name}")


def replay(workdir):
    results = {setup: observe(setup, workdir / setup) for setup in SETUPS}
    report(results)
    found = differences(results)
    if found:
        print("\nNOT REPRODUCED: not the published result for " + "; ".join(found) + ".")
        return 1
    print("\nREPRODUCED: all three libraries shift the columns of both bad files. In datasets and LlamaIndex,\n"
          "index_col=False repairs the trailing commas and cuts text off the row with the stray comma.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep the environments here (default: a temporary directory)")
    parser.add_argument("--probe", choices=SETUPS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        return probe(args.probe)
    try:
        if not (3, 12) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.12 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return replay(args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="shifted-columns-", ignore_cleanup_errors=True) as temporary:
            return replay(Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the replay. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
