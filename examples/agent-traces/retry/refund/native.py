"""Run the shared crash harness with a native graph or an isolated SDK activity."""
import argparse
from importlib.metadata import version
import json
import sys

from check import CASES, exercise, verify


def run(engine):
    if engine == "langgraph":
        script = "graph_worker.py"
        packages = ("langgraph", "langgraph-checkpoint", "langgraph-checkpoint-sqlite")
        cases = [case for case in CASES if case != "restart"]
    else:
        script = "activity_worker.py"
        packages = ("temporalio",)
        # The activity receives a fixed snapshot. It has no model or checkpoint.
        cases = [case for case in CASES if case not in {"restart", "model-interrupt"}]
    results = {case: exercise(case, script) for case in cases}
    record = {
        "engine": engine,
        "python": sys.version.split()[0],
        "versions": {name: version(name) for name in packages},
        "results": results,
    }
    print(json.dumps(record, indent=2))
    for case, result in results.items():
        verify(case, result)
        expected_calls = 0 if engine == "activity" else 1 + (case == "model-interrupt")
        if result["model_calls"] != expected_calls:
            raise RuntimeError(f"Unexpected model work for {case}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("langgraph", "activity"))
    run(parser.parse_args().engine)
