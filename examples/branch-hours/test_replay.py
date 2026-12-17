import unittest
from replay import corpus, filtered, lexical, predict, rows, score


class TestHours(unittest.TestCase):
    def setUp(self):
        self.f = rows("hours.csv")
        self.q = rows("questions.csv")
        self.good = [predict(q, self.f, filtered) for q in self.q]

    def check(self, case, expected, **change):
        candidate = [item.copy() for item in self.good]
        candidate[case-1].update(change)
        self.assertEqual(score(candidate, self.q, self.f)[case-1]["verdict"], expected)

    def test_order(self):
        self.assertEqual(len(self.q), 14)
        self.assertEqual([predict(q, self.f[::-1], filtered) for q in self.q], self.good)
        self.assertEqual({x["verdict"] for x in score(self.good, self.q, self.f)}, {"pass"})

    def test_dates(self):
        self.assertEqual([x["answer"] for x in self.good[:5]],
                         ["16:00", "13:00", "18:00", "18:00", "closed"])
        self.assertEqual([x["answer"] for x in self.good[5:10]],
                         ["closed", "closed", "18:00", "22:00", "18:00"])

    def test_bad_citation_same_time(self):
        self.assertEqual(self.good[2]["answer"], self.good[3]["answer"])
        self.check(3, "citation", citation=self.good[3]["citation"])

    def test_error_location(self):
        self.check(1, "retrieval", retrieved=["C1"])
        self.check(1, "answer", answer="18:00")
        self.check(2, "invalid trace", retrieved=["L404"])
        self.check(11, "missing evidence", answer="18:00")
        self.check(12, "missing evidence", answer="16:00")

    def test_withheld(self):
        self.assertTrue(all(r["branch"]=="Lime Grove" for r in corpus(self.q[-1], self.f)))
        self.check(14, "invalid trace", retrieved=["C3"])
        self.check(14, "missing evidence", retrieved=["L3"], answer="13:00")
        self.check(13, "citation", citation=self.good[1]["citation"])

    def test_incomplete(self):
        for items in [self.good[:-1], self.good+[self.good[0]], self.good[:-1]+[self.good[0]]]:
            with self.assertRaises(ValueError):
                score(items, self.q, self.f)

    def test_clock_matches_day_number(self):
        day16 = self.q[2]
        self.assertEqual(lexical(day16, self.f)[0]["id"], "C3")
        # Removing clock strings leaves a tie. C1 wins by source order.
        without_hours = [dict(row, close="") for row in self.f]
        self.assertEqual(lexical(day16, without_hours)[0]["id"], "C1")

    def test_reader_evidence(self):
        import json
        from replay import ROOT
        for number, group in enumerate([self.q[:-1], self.q[-1:]], 1):
            supplied = json.loads((ROOT / f"reader-input-{number}.json").read_text())
            self.assertEqual(supplied, {
                "records": corpus(group[0], self.f),
                "questions": [dict(id=q["id"], question=q["question"]) for q in group],
            })
        result = json.loads((ROOT / "reader.json").read_text())
        self.assertEqual({x["verdict"] for x in score(result, self.q, self.f)}, {"pass"})
        for method, answer in [(lexical, "unknown"), (filtered, "18:00")]:
            run = json.loads((ROOT / f"case03-{method.__name__}.json").read_text())
            self.assertEqual(run["input"]["records"], method(self.q[2], self.f))
            self.assertEqual(run["input"]["questions"], [dict(id="03",question=self.q[2]["question"])])
            self.assertEqual(run["output"][0]["answer"], answer)
            self.assertEqual(run["output"][0]["citation"],
                             "" if answer == "unknown" else self.f[0]["source"])

    def test_baseline(self):
        report = score([predict(q, self.f, lexical) for q in self.q], self.q, self.f)
        self.assertEqual([x["id"] for x in report if x["verdict"] != "pass"],
                         ["03", "05", "13", "14"])


if __name__ == "__main__":
    unittest.main()
