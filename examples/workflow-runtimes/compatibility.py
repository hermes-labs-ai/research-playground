"""Compare exported rows, task arithmetic and InstanceAnalyzer at three WfCommons commits."""

import argparse
import json
import subprocess
from importlib.metadata import distribution
from math import fsum
from pathlib import Path
from statistics import fmean

import wfcommons
from wfcommons import InstanceAnalyzer

from check import compare, runtimes
from records import omit_one_zero, omit_row, round_trip, verified_records
from replay import sample, verify_schema

BASE = "8456231f1e33021b4c35f1d921ea631ec7dd094d"
MERGE = "daef6098ff56d2f46482f191122e4525daa8c1b0"
OPTIONAL = "07ba0f58825dd8c36886da0b14bf6f5dfaa434c4"


def describe(values):
    mean = f"{fmean(values):.6f}" if values else "n/a"
    samples = f"  {values}" if len(values) <= 3 else ""
    return f"{len(values)} / {values.count(0)} / {fsum(values):.3f} / {mean}{samples}"


def check_case(label, doc, key, schema, revision):
    source = runtimes(doc)
    missing = source[key] is None
    names = {t["id"]: t["name"] for t in doc["workflow"]["specification"]["tasks"]}
    prefix = names[key].split("_ID")[0]
    recorded = [v for k, v in source.items() if names[k].startswith(prefix) and v is not None]
    filled = recorded + ([0] if missing else [])

    run = round_trip(doc, schema)
    diff = compare(doc, run.instance)
    added = [{"id": key, "before": None, "after": 0}] if missing and revision == BASE else []
    if diff["changes"] != added:
        raise ValueError(f"{label}: unexpected export changes {diff['changes']}")

    task = run.workflow.tasks[key]
    flag = getattr(task, "has_execution", "-")
    unknown = missing and revision == OPTIONAL
    expected_runtime = 0 if missing and not unknown else source[key]
    expected_flag = not missing if revision == MERGE else "-"
    if task.runtime != expected_runtime or flag != expected_flag:
        raise ValueError(f"{label}: unexpected runtime or execution flag for {key}")

    values = [t.runtime for t in run.workflow.tasks.values() if t.name.startswith(prefix)]
    try:
        total = f"{sum(values):.3f}"
    except TypeError:
        total = "TypeError"
    if total != ("TypeError" if unknown else f"{fsum(recorded):.3f}"):
        raise ValueError(f"{label}: unexpected result from sum()")

    analyzer = InstanceAnalyzer()
    analyzer.append_instance(run)
    runtime = analyzer.build_summary([prefix])[prefix]["runtime"]
    data = runtime["data"]
    expected = sorted(recorded if revision == OPTIONAL else filled)
    if sorted(data) != expected or sorted(v for v in values if v is not None) != expected:
        raise ValueError(f"{label}: unexpected samples for {prefix}")
    if not data and any(runtime[k] is not None for k in ("min", "max", "distribution")):
        raise ValueError(f"{label}: expected no bounds or fit for an empty sample")
    print(label, key, f"{diff['source_rows']} → {diff['export_rows']}", task.runtime,
          flag, total, prefix, describe(data), sep=" | ", flush=True)
    if unknown:
        summary = analyzer.build_summary([prefix], default_runtime=0)
        imputed = summary[prefix]["runtime"]["data"]
        if sorted(imputed) != sorted(filled) or task.runtime is not None:
            raise ValueError(f"{label}: unexpected zero fill or changed task")
        again = analyzer.build_summary([prefix])[prefix]["runtime"]["data"]
        if sorted(again) != expected or sorted(runtime["data"]) != expected:
            raise ValueError(f"{label}: zero fill leaked into a default summary")
        print("  default_runtime=0", describe(imputed), sep=" | ", flush=True)


def run(schema, instances):
    verify_schema(schema)
    source = Path(wfcommons.__file__).resolve().parents[1]
    if (source / ".git").exists():
        revision = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    else:
        origin = distribution("wfcommons").read_text("direct_url.json")
        revision = json.loads(origin or "{}").get("vcs_info", {}).get("commit_id")
    if revision not in (BASE, MERGE, OPTIONAL):
        raise ValueError(f"expected a pinned WfCommons checkout, found {revision}")
    print(revision)
    print("case | ID | rows in → out | runtime | has_execution | sum | prefix | n / zeros / total / mean (s)")
    check_case("zero", sample(True), "b", schema, revision)
    check_case("missing", sample(False), "b", schema, revision)
    if instances:
        for path, doc, (_, _, zeros) in verified_records(instances):
            if path.name == "montage-chameleon-2mass-02d-001.json":
                key = "mBgModel_ID0000173"
                check_case(path.stem, doc, key, schema, revision)
                check_case(path.stem + " edited", omit_row(doc, key), key, schema, revision)
            if zeros:
                key, edited = omit_one_zero(doc)
                check_case(path.stem, doc, key, schema, revision)
                check_case(path.stem + " edited", edited, key, schema, revision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schema", type=Path)
    parser.add_argument("--instances", type=Path, help="also check the pinned WfInstances copies")
    args = parser.parse_args()
    run(args.schema, args.instances)
