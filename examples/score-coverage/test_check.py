import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Check(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((HERE / "complete.json").read_text())
        self.run_record = self.report["results"][0]
        self.result = self.run_record["experiment_result"]
        self.rows = self.result["item_results"]

    def invoke(self, code, *messages, filename="-", raw=None, plan="plan.json"):
        proc = subprocess.run(
            [sys.executable, "check.py", plan, filename], cwd=HERE,
            input=raw if raw is not None else json.dumps(self.report),
            capture_output=True, text=True, timeout=5)
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("PRIVATE", proc.stdout + proc.stderr)
        for text in messages:
            self.assertIn(text, proc.stdout)

    def test_examples(self):
        self.invoke(0, "scored 3/3", "target met", filename="complete.json")
        self.invoke(1, "scored 2/3", "target open", filename="gap.json")
        self.invoke(1, "scored 3/3", "target missed", filename="zero.json")

    def test_absent_row_and_a_null_score(self):
        self.rows.pop()
        self.rows[0]["evaluations"][0]["value"] = None
        self.invoke(1, "Absent rows 1 | unscored rows 1", "Possible passes 1 to 3")

    def test_complete_even_if_only_nine_pass(self):
        self.rows[0]["evaluations"][0]["value"] = 0
        self.result["run_evaluations"][0]["value"] = 0.9
        self.rows.extend(dict(item=dict(id=i), evaluations=[dict(name="exact_match", value=1)])
                         for i in "DEFGHIJ")
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            plan.write_text(json.dumps(dict(script_path="experiment.py", item_ids=list("ABCDEFGHIJ"))))
            self.invoke(0, "target met", plan=plan)
            self.rows.pop(0)
            self.result["run_evaluations"][0]["value"] = 1
            self.invoke(1, "scored 9/10", "target met", plan=plan)
            plan.write_text('{"script_path":"experiment.py","item_ids":["A","A"]}')
            self.invoke(2, plan=plan)

    def test_wrong_or_duplicate_ids(self):
        for key in ["PRIVATE", "B", "", 5]:
            self.rows[0]["item"]["id"] = key
            self.invoke(2)

    def test_malformed_reports_do_not_echo_content(self):
        for raw in ['{"PRIVATE":1, "PRIVATE":2}', '["PRIVATE"]', 'NaN', 'PRIVATE']:
            self.invoke(2, raw=raw)
        self.invoke(2, filename="absent-PRIVATE.json")

    def test_duplicate_or_nonbinary_values(self):
        row = self.rows[0]
        for bad in [True, "1", 0.5, 2, -1]:
            row["evaluations"] = [dict(name="exact_match", value=bad)]
            self.invoke(2)
        row["evaluations"] = [dict(name="exact_match", value=1)] * 2
        self.invoke(2)

    def test_non_target_metric_and_private_data(self):
        self.rows.reverse()
        self.rows[0]["input"] = "PRIVATE"
        self.rows[0]["evaluations"].append(dict(name="other", value=0))
        self.invoke(0)

    def test_report_inconsistent(self):
        self.run_record["status"] = "error"
        self.invoke(2)
        self.run_record["status"] = "passed"
        self.result["run_evaluations"][0]["value"] = 0.9
        self.invoke(2)
        self.result["run_evaluations"][0]["value"] = 1
        self.report["results"].append(self.run_record)
        self.invoke(2)

    def test_empty_input_is_no_evidence(self):
        self.rows.clear()
        self.result["run_evaluations"][0]["value"] = 0
        self.invoke(1, "scored 0/3", "Possible passes 0 to 3", "target open")


if __name__ == "__main__":
    unittest.main()
