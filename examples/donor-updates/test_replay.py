"""Rebuild the scored pairs from saved responses and check the browser snapshot."""

import csv
import json
import unittest
from hashlib import sha256
from itertools import product
from pathlib import Path

from replay import ROWS, app, compare, counts

HERE = Path(__file__).parent
PROMPTS = json.loads((HERE / "records/prompts.json").read_text())
MODELS = {
    "qwen2.5:1.5b": "65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b",
    "qwen3.5:0.8b": "f3817196d142eaf72ce79dfebe53dcb20bd21da87ce13e138a8f8e10a866b3a4",
}
APPEALS = {
    "Library": (800, 200, 1000),
    "Kitchen": (530, 120, 800),
    "Minibus": (1100, 300, 1000),
    "Orchard": (650, 400, 1000),
}
STATES = ["RECEIVED", "PLEDGED", "MISSING"]


def decide(appeal, status):
    base, entry, target = APPEALS[appeal]
    if status == "MISSING":
        return {"gbp": None, "goal": "HOLD"}
    total = base + (entry if status == "RECEIVED" else 0)
    return {"gbp": total, "goal": "MET" if total >= target else "OPEN"}


def fields(r, prefix):
    cash = r[prefix + "_gbp"]
    return {"gbp": None if cash == "null" else int(cash), "goal": r[prefix + "_goal"]}


class TestReplay(unittest.TestCase):
    def load(self, file, path):
        records = {}
        for line in (HERE / "records" / file).read_text().splitlines():
            r = json.loads(line)
            key = r["id"], r["model"]
            self.assertNotIn(key, records)
            self.assertEqual(r["digest"], MODELS[r["model"]])
            prompt = PROMPTS[r["id"]][path]
            self.assertEqual(sha256(prompt.encode()).hexdigest(), r["prompt_sha256"])
            self.assertEqual(r["stop"], "stop")
            records[key] = json.loads(r["response"])
        self.assertEqual(
            set(records),
            set(product([k for k, v in PROMPTS.items() if path in v], MODELS)),
        )
        return records

    def test_saved_outputs(self):
        direct = self.load("results.jsonl", "direct")
        extracted = self.load("extraction.jsonl", "extract")
        self.assertEqual((len(direct), len(extracted)), (96, 48))
        with (HERE / "paired.csv").open() as f:
            self.assertEqual(ROWS, list(csv.DictReader(f)))
        self.assertCountEqual([(r["case"], r["model"]) for r in ROWS], list(extracted))
        self.assertCountEqual(
            [(r["appeal"], r["status"], r["first_row"], r["model"]) for r in ROWS],
            list(product(APPEALS, STATES, ["Monday", "Tuesday"], MODELS)),
        )
        for r in ROWS:
            key = r["case"], r["model"]
            prompt = PROMPTS[key[0]]
            a, b, t = APPEALS[r["appeal"]]
            self.assertEqual(
                (int(r["monday_gbp"]), int(r["tuesday_gbp"]), int(r["target_gbp"])),
                (a, b, t),
            )
            lines = [
                f"Monday confirmed: GBP {a}",
                f"Tuesday new entry: GBP {b} | status: {r['status']}",
            ]
            if r["first_row"] == "Tuesday":
                lines.reverse()
            for text in prompt.values():
                self.assertEqual(
                    text.splitlines()[1:],
                    [f"Appeal: {r['appeal']} | goal: GBP {t}", *lines],
                )
            self.assertEqual(decide(r["appeal"], r["status"]), fields(r, "expected"))
            self.assertEqual(direct[key], fields(r, "direct"))
            self.assertIn(r["extracted_status"], STATES)
            self.assertEqual(extracted[key], {"status": r["extracted_status"]})
            self.assertEqual(
                decide(r["appeal"], r["extracted_status"]), fields(r, "calculated")
            )
            self.assertEqual(
                r["change"],
                {
                    (False, True): "FIXED",
                    (True, False): "REGRESSION",
                    (True, True): "CORRECT BOTH",
                }[compare(r)],
            )

        # Each additional prompt shares its first four lines with one scored case.
        gold = {PROMPTS[r["case"]]["direct"]: fields(r, "expected") for r in ROWS}
        other = [
            direct[key]
            == gold[PROMPTS[key[0]]["direct"].split("\nCandidate totals")[0]]
            for key in direct.keys() - extracted.keys()
        ]
        self.assertEqual((len(other), sum(other)), (48, 12))

    def test_reversals(self):
        self.assertEqual(
            counts(ROWS),
            {
                "direct": 15,
                "revised": 44,
                "fixed": 33,
                "lost": 4,
                "both": 11,
                "neither": 0,
            },
        )
        lost = [r for r in ROWS if compare(r) == (True, False)]
        self.assertCountEqual([r["case"] for r in lost], ["D12", "D13", "D17", "D48"])
        for r in lost:
            self.assertEqual(
                (r["status"], r["first_row"], r["extracted_status"], r["model"]),
                ("MISSING", "Tuesday", "RECEIVED", "qwen3.5:0.8b"),
            )
        self.assertEqual(
            counts(ROWS, True),
            {
                "direct": 15,
                "revised": 48,
                "fixed": 33,
                "lost": 0,
                "both": 15,
                "neither": 0,
            },
        )
        self.assertEqual(counts(ROWS)["lost"], 4)
        out, defs = app.run()
        self.assertTrue(out)
        self.assertEqual(defs["appeal"].value, "Library")
        self.assertFalse(defs["gate"].value)


if __name__ == "__main__":
    unittest.main()
