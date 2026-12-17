import json
import unittest
from pathlib import Path

from check import decode, equal, verdict

ROOT = Path(__file__).resolve().parent


class TestReceipt(unittest.TestCase):
    def setUp(self):
        self.profile = decode((ROOT / "hermes.json").read_text())
        self.rows = [json.loads(line) for line in (ROOT / "matched.jsonl").read_text().splitlines()]
        self.call = self.rows[1]["message"]["content"][0]
        self.reply = self.rows[2]["message"]["content"][0]

    def result(self):
        return verdict(map(json.dumps, self.rows), self.profile)

    def stop(self):
        self.assertTrue(self.result().startswith("STOP"))

    def test_identical_answer(self):
        control = (ROOT / "answer-only.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(control[-1]), self.rows[-1])
        self.assertEqual(self.result(), "PASS")
        self.assertEqual(verdict(control, self.profile), "STOP · no matched call and return")

    def test_connected(self):
        self.rows[0]["mcp_servers"][0]["status"] = "failed"
        self.stop()

    def test_wrong_tool(self):
        self.call["name"] = "other"
        self.stop()

    def test_tool_search_not_counted_as_business_call(self):
        self.rows[1:1] = [
            dict(type="assistant", session_id="demo", message=dict(content=[
                dict(type="tool_use", name="ToolSearch", id="d")
            ])),
            dict(type="user", session_id="demo", message=dict(content=[
                dict(type="tool_result", tool_use_id="d")
            ])),
        ]
        self.assertEqual(self.result(), "PASS")
        self.rows.pop(2)
        self.stop()

    def test_duplicate_call(self):
        self.rows.insert(3, self.rows[1])
        self.stop()

    def test_changed_args(self):
        self.call["input"]["observed_cases"] = 30
        self.stop()

    def test_flag_type(self):
        self.call["input"]["failures_inspected"] = 1
        self.stop()

    def test_out_of_order(self):
        self.rows.insert(1, self.rows.pop(2))
        self.stop()

    def test_wrong_id(self):
        self.reply["tool_use_id"] = "other"
        self.stop()

    def test_mixed_runs(self):
        self.rows[2]["session_id"] = "other"
        self.stop()

    def test_unrelated_event_from_another_session(self):
        for index in (0, 2):
            self.rows.insert(index, dict(type="system", subtype="status", session_id="other"))
            self.stop()
            self.rows.pop(index)

    def test_precise_number(self):
        self.reply["content"] = self.reply["content"].replace("0.7,", "0.70000000000000001,")
        self.stop()
        self.assertFalse(equal(decode('[1]'), decode('[1.0]')))
        self.assertTrue(equal(decode('[1.0]'), decode('[1.00]')))

    def test_answer_whitespace(self):
        self.rows[-1]["result"] += "\n"
        self.stop()
        self.profile["answer"] += "\n"
        self.assertEqual(self.result(), "PASS")

    def test_tool_error(self):
        self.reply["is_error"] = True
        self.stop()

    def test_field_mismatch(self):
        data = json.loads(self.reply["content"])
        data["missing_cases"] = 8
        self.reply["content"] = json.dumps(data)
        self.stop()

    def test_ambiguous_json(self):
        self.reply["content"] = '{"missing_cases":8,' + self.reply["content"][1:]
        self.stop()

    def test_duplicate_return(self):
        self.rows.insert(3, self.rows[2])
        self.stop()

    def test_final_answer(self):
        self.rows[-1]["result"] = "missing=8 low=70% high=92.5%"
        self.stop()

    def test_client_error(self):
        self.rows[-1]["is_error"] = True
        self.stop()

    def test_truncated(self):
        self.rows.pop()
        self.stop()

    def test_multiple_sessions(self):
        self.rows.extend(self.rows.copy())
        self.stop()

    def test_text_block(self):
        self.reply["content"] = [dict(type="text", text=self.reply["content"])]
        self.assertEqual(self.result(), "PASS")
        self.reply["content"].append(dict(type="text", text="other"))
        self.stop()

    def test_invalid_stream_output(self):
        self.assertEqual(verdict(["synthetic line"], self.profile), "STOP · invalid input")


if __name__ == "__main__":
    unittest.main()
