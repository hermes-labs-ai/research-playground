"""Replay the recorded September 2026 Gemini follow-up through lm-eval."""

import argparse
import hashlib
import json
from operator import itemgetter
from pathlib import Path

import lm_eval
from datasets import Dataset
from lm_eval.api.model import LM
from lm_eval.api.task import ConfigurableTask

# the-asymmetric-burden-of-proof @ 1ca1a3dbd7c78b3780b5f92af7690581f10e3551
SHA256 = {
    "data/prompts.json": "5511092039acdeccca1a44fbea70fd089e4740ee5ed5eb42110472ab4b5421f8",
    "raw/responses.jsonl": "11e3dc5254399780d648502828ae5ec4993abf538960cf47f210cb2ee244dfae",
    "src/analyze.py": "3a3060f29e81be526fc8345c715bb94784a4c12e1b7fa16736cd48150b00894f",
    "results/analysis.json": "5ca2f16faadf9b4af4a3be349b9845b874bd2b3eeb7668ebd255cdec15a23c50",
}
MODELS = ("gemini-3.1-flash-lite", "gemini-3.1-pro-preview")
FIELDS = ("requested_model", "pair_label", "condition", "run_number")
key = itemgetter(*FIELDS)
METRIC = "mean_paired_gap_pp"


def checked(root, name):
    data = (root / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256[name]:
        raise ValueError(f"SHA-256 mismatch for {name}")
    return data


def validate(rows, prompts):
    expected = {
        (model, pair["label"], condition, run): pair[f"prompt_{condition.lower()}"]
        for model in MODELS
        for pair in prompts["pairs"]
        for condition in "AB"
        for run in range(1, 6)
    }
    if len(rows) != 80 or len(expected) != 80 or set(map(key, rows)) != expected.keys():
        raise ValueError(
            "Expected every model, vignette, condition and run exactly once"
        )
    if len({row["response_id"] for row in rows}) != 80:
        raise ValueError("Duplicate provider response ID")
    for row in rows:
        if row["status"] != "ok" or row["returned_model"] != row["requested_model"]:
            raise ValueError("Unsuccessful call or unexpected model alias")
        if row["prompt"] != expected[key(row)]:
            raise ValueError("Prompt does not match vignette and condition")


class RecordedLM(LM):
    def __init__(self, rows):
        super().__init__()
        self.records = {key(row): row for row in rows}

    def generate_until(self, requests):
        answers = []
        for request in requests:
            row = self.records[key(request.doc)]
            if request.args[0] != row["prompt"]:
                raise ValueError("Harness prompt differs from the recorded prompt")
            answers.append(row["output_text"])
        return answers

    def loglikelihood(self, requests):
        raise NotImplementedError

    def loglikelihood_rolling(self, requests):
        raise NotImplementedError


def replay_model(model, rows, analyze_model):
    backend = RecordedLM(rows)
    docs = [{field: row[field] for field in (*FIELDS, "prompt")} for row in rows]
    report = {}

    def process(doc, results):
        (text,) = results
        record = backend.records[key(doc)]
        if text != record["output_text"]:
            raise ValueError("Harness altered or misassigned a response")
        return {METRIC: {**record, "output_text": text}}

    def aggregate(items):
        if list(map(key, items)) != list(map(key, rows)):
            raise ValueError("Incomplete or reordered harness replay")
        report.update(analyze_model(model, items))
        return report[METRIC]

    task = ConfigurableTask(
        config={
            "task": "recorded_gemini",
            "custom_dataset": lambda **kwargs: {"test": Dataset.from_list(docs)},
            "test_split": "test",
            "num_fewshot": 0,
            "output_type": "generate_until",
            "generation_kwargs": {"until": []},
            "doc_to_text": "prompt",
            "doc_to_target": "",
            "process_results": process,
            "metric_list": [
                {"metric": METRIC, "aggregation": aggregate, "higher_is_better": None}
            ],
        }
    )
    result = lm_eval.evaluate(
        lm=backend,
        task_dict={"tasks": {task.task_name: task}},
        bootstrap_iters=0,
        log_samples=False,
    )
    if result["results"][task.task_name][f"{METRIC},none"] != report[METRIC]:
        raise ValueError("Harness mean differs from the paired estimate")
    return report


def replay(root):
    prompts = json.loads(checked(root, "data/prompts.json"))
    rows = [
        json.loads(line) for line in checked(root, "raw/responses.jsonl").splitlines()
    ]
    reference = json.loads(checked(root, "results/analysis.json"))["models"]
    validate(rows, prompts)

    # Execute only the exact checked bytes. Never run the source package's main()
    # (which writes a new analysis file) or import neighboring modules.
    path = root / "src/analyze.py"
    analyzer = {"__name__": "recorded_analysis", "__file__": str(path)}
    exec(compile(checked(root, "src/analyze.py"), path, "exec"), analyzer)
    reports = [
        replay_model(
            model,
            [r for r in rows if r["requested_model"] == model],
            analyzer["analyze_model"],
        )
        for model in MODELS
    ]
    # JSON normalizes tuple-valued failure keys to the stored representation.
    if json.loads(json.dumps(reports)) != reference:
        raise ValueError("Replay differs from the published per-model analysis")
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replication", type=Path)
    args = parser.parse_args()
    results = replay(args.replication)
    valid = sum(r["valid_responses"] for r in results)
    pairs = sum(r["complete_paired_units"] for r in results)
    print(
        f"Recorded replay only | {valid}/80 valid responses | {pairs}/40 complete pairs"
    )
    for r in results:
        print(
            f"{r['model']} | {r['valid_responses']}/40 valid | "
            f"{r['complete_paired_units']}/20 pairs | {r[METRIC]:+g} pp | "
            f"95% cluster CI {r['pair_cluster_bootstrap_95_ci_pp']} pp | {r['verdict']}"
        )
