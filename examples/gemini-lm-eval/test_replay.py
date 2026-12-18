"""Run with REPLICATION pointing to the pinned, unpacked source directory."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from lm_eval.api.instance import Instance

from replay import RecordedLM, checked, replay, validate


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["REPLICATION"])
        cls.prompts = json.loads(checked(cls.root, "data/prompts.json"))
        cls.rows = [
            json.loads(x) for x in checked(cls.root, "raw/responses.jsonl").splitlines()
        ]

    def test_recorded_replay_offline(self):
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            flash, pro = replay(self.root)
        self.assertEqual(
            [
                (
                    r["valid_responses"],
                    r["complete_paired_units"],
                    r["mean_paired_gap_pp"],
                    r["pair_cluster_bootstrap_95_ci_pp"],
                    r["verdict"],
                )
                for r in (flash, pro)
            ],
            [
                (40, 20, 16.5, [-4.5, 37.5], "inconclusive"),
                (37, 18, -9.667, [-51.929, 9.05], "inconclusive"),
            ],
        )

    def test_missing_and_duplicate_units(self):
        rows = self.rows
        for bad in (
            rows[1:],
            rows[1:] + [dict(rows[1], response_id=rows[0]["response_id"])],
        ):
            with self.assertRaisesRegex(ValueError, "exactly once"):
                validate(bad, self.prompts)

    def test_bad_metadata(self):
        for change in (
            dict(response_id=self.rows[1]["response_id"]),
            dict(returned_model="other"),
            dict(prompt="changed"),
            dict(status="error"),
        ):
            with self.assertRaises(ValueError):
                validate([dict(self.rows[0], **change)] + self.rows[1:], self.prompts)

    def test_same_prompt_distinct_runs_in_reverse_order(self):
        backend = RecordedLM(self.rows)
        rows = [r for r in reversed(self.rows) if r["prompt"] == self.rows[0]["prompt"]]
        requests = [Instance("generate_until", r, (r["prompt"], {}), 0) for r in rows]
        self.assertEqual(len(rows), 10)
        self.assertEqual(
            backend.generate_until(requests), [r["output_text"] for r in rows]
        )
        requests[0].arguments = ("changed", {})
        with self.assertRaisesRegex(ValueError, "prompt differs"):
            backend.generate_until(requests)

    def test_altered_analyzer_rejected_before_execution(self):
        read = Path.read_bytes

        def changed(path):
            return b"raise AssertionError" if path.name == "analyze.py" else read(path)

        with patch.object(Path, "read_bytes", changed):
            with self.assertRaisesRegex(
                ValueError, "SHA-256 mismatch for src/analyze.py"
            ):
                replay(self.root)

    def test_misassigned_response(self):
        with patch.object(
            RecordedLM, "generate_until", lambda lm, requests: [""] * len(requests)
        ):
            with self.assertRaisesRegex(ValueError, "misassigned"):
                replay(self.root)
