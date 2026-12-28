import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATES = ("scores fall with rank", "scores rise with rank", "mixed", "not decidable")
FALL, RISE, MIXED, UNDECIDED = STATES


def query(*scores, ids="abcdefgh", **extra):
    return {"results": [{"id": i, "score": s} for i, s in zip(ids, scores)], **extra}


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def invoke(self, code, data, *messages, options=()):
        path = self.folder / "scores.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), "utf-8")
        return self.run_check(code, path, *options, messages=messages)

    def run_check(self, code, *args, messages=()):
        proc = subprocess.run([sys.executable, "-B", HERE / "check.py", *args],
                              capture_output=True, text=True, timeout=30, check=False)
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, code, output)
        self.assertNotIn("Traceback", output)
        self.assertNotRegex(output.lower(), r"\b(safe|correct|fine|passed|ok)\b")
        for text in messages:
            self.assertIn(text, output)
        return output

    def states(self, code, *queries):
        """Check the exit code and the four counts, and return the output."""
        *queries, counts = queries
        return self.invoke(code, list(queries), *(f"{state}: {n}\n" for state, n in zip(STATES, counts)))


class Direction(Check):
    def test_falling(self):
        self.states(0, query(0.98, 0.8, 0.6), (1, 0, 0, 0))

    def test_rising(self):
        output = self.states(1, query(0.04, 0.4, 0.8), (0, 1, 0, 0))
        self.assertIn("higher as better would reverse this order", output)

    def test_negative_scores(self):
        self.states(0, query(-0.2, -1.5, -3), (1, 0, 0, 0))
        self.states(1, query(-3, -1.5, -0.2), (0, 1, 0, 0))

    def test_one_or_no_result(self):
        self.states(2, query(0.9), (0, 0, 0, 1))
        self.states(2, query(), (0, 0, 0, 1))

    def test_all_equal(self):
        self.states(2, query(0, 0, 0), (0, 0, 0, 1))
        self.states(2, query(1, 1.0), (0, 0, 0, 1))

    def test_partial_ties_are_named(self):
        for scores in ((0.9, 0.9, 0.5), (0.9, 0.5, 0.5), (0.9, 0.7, 0.7, 0.5)):
            with self.subTest(scores):
                self.assertIn("some scores are equal", self.states(0, query(*scores), (1, 0, 0, 0)))
                self.assertIn("some scores are equal", self.states(1, query(*scores[::-1]), (0, 1, 0, 0)))

    def test_unusable_scores(self):
        for score in (None, float("nan"), float("inf"), "0.7", True, [0.7]):
            for position in range(3):
                scores = [0.9, 0.8, 0.6]
                scores[position] = score
                with self.subTest(scores):
                    self.states(2, query(*scores), (0, 0, 0, 1))

    def test_score_key_missing(self):
        self.states(2, {"results": [{"id": "a", "score": 0.9}, {"id": "b"}]}, (0, 0, 0, 1))

    def test_very_large_numbers(self):
        self.states(0, query(10 ** 400, 1.5), (1, 0, 0, 0))

    def test_reranked_list(self):
        # A reranker moved the third result to the top and left the old scores in place.
        self.states(2, query(0.6, 0.98, 0.8, 0.3), (0, 0, 1, 0))

    def test_mmr_style_list(self):
        # The closest result comes first, then results chosen for variety.
        self.states(2, query(0.98, 0.3, 0.8, 0.6), (0, 0, 1, 0))

    def test_query_sets(self):
        fall, rise, mixed, one = query(3, 2, 1), query(1, 2, 3), query(2, 3, 1), query(1)
        self.states(2, fall, one, (1, 0, 0, 1))
        self.states(2, fall, mixed, (1, 0, 1, 0))
        self.states(1, fall, rise, mixed, one, (1, 1, 1, 1))


class ExactMatch(Check):
    def exact(self, code, data, highest, lowest, *messages):
        total = sum("exact_match" in q for q in data)
        return self.invoke(code, data, f"single highest score: {highest} of {total} queries",
                           f"single lowest score: {lowest} of {total} queries", *messages)

    def test_highest_and_lowest(self):
        self.exact(0, [query(0.9, 0.8, 0.1, exact_match="a")], 1, 0)
        self.exact(1, [query(0, 0.4, 0.8, exact_match="a")] * 3, 0, 3)

    def test_not_given(self):
        self.invoke(0, [query(3, 2, 1)], "No query names an exact match")

    def test_given_for_some_queries(self):
        self.exact(0, [query(3, 2, 1), query(3, 2, 1, exact_match="a")], 1, 0, "1 of 2 queries name")

    def test_distances_sorted_from_high_to_low(self):
        # The scores fall, but the exact match is last. This must not look like a clean result.
        self.exact(2, [query(0.8, 0.4, 0, exact_match="c")], 0, 1, "did not hold the highest score in every query")

    def test_neither(self):
        self.exact(2, [query(0.9, 0.8, 0.1, exact_match="b")], 0, 0, "neither: 1")

    def test_not_among_the_results(self):
        for name in ("z", None, 1, "A"):
            with self.subTest(name):
                self.exact(2, [query(0.9, 0.8, 0.1, exact_match=name)], 0, 0, "could not be decided: 1")
        self.exact(1, [query(0.1, 0.8, 0.9, exact_match="z")], 0, 0, "could not be decided: 1")

    def test_number_and_text_ids_differ(self):
        self.exact(2, [query(3, 2, 1, ids=[1, 2, 3], exact_match="1")], 0, 0, "could not be decided: 1")
        self.exact(0, [query(3, 2, 1, ids=[1, 2, 3], exact_match=1)], 1, 0)

    def test_duplicate_texts_tie_with_the_exact_match(self):
        self.exact(2, [query(0.98, 0.98, 0.3, exact_match="a")], 0, 0, "could not be decided: 1")
        self.exact(1, [query(0, 0, 0.8, exact_match="b")], 0, 0, "could not be decided: 1")

    def test_tie_elsewhere_does_not_matter(self):
        self.exact(0, [query(0.98, 0.3, 0.3, exact_match="a")], 1, 0)

    def test_id_returned_twice(self):
        self.exact(2, [query(0.98, 0.5, 0.3, ids="aab", exact_match="a")], 0, 0, "could not be decided: 1")

    def test_unusable_scores(self):
        self.exact(2, [query(0.98, None, 0.3, exact_match="a")], 0, 0, "could not be decided: 1")
        self.exact(2, [query(0.98, exact_match="a")], 0, 0, "could not be decided: 1")


class Cutoff(Check):
    def cut(self, code, data, cutoff, *messages):
        return self.invoke(code, data, *messages, options=("--cutoff", cutoff))

    def test_keeps_the_last_results_when_scores_rise(self):
        self.cut(1, [query(0.04, 0.4, 0.8, 1.4, 1.8)], "0.7",
                 'keeps 3 of 5: #3 "c" 0.8, #4 "d" 1.4, #5 "e" 1.8', 'drops 2 of 5: #1 "a" 0.04, #2 "b" 0.4')

    def test_equal_to_the_cutoff_is_kept(self):
        self.cut(0, [query(0.9, 0.7, 0.6)], "0.7", 'keeps 2 of 3: #1 "a" 0.9, #2 "b" 0.7', 'drops 1 of 3: #3 "c" 0.6')

    def test_keeps_nothing(self):
        self.cut(0, [query(0.6, 0.5)], "0.7", "keeps 0 of 2: none", "drops 2 of 2")

    def test_drops_nothing(self):
        self.cut(0, [query(0.6, 0.5)], "-1", "keeps 2 of 2", "drops 0 of 2: none")

    def test_unusable_score_is_neither_kept_nor_dropped(self):
        self.cut(2, [query(0.9, None, float("nan"), 0.1)], "0.7",
                 "keeps 1 of 4", "drops 1 of 4", 'cannot compare 2 of 4: #2 "b", #3 "c"')

    def test_not_a_number(self):
        for cutoff in ("nan", "inf", "high", ""):
            with self.subTest(cutoff):
                self.cut(2, [query(0.9, 0.1)], cutoff, "argument --cutoff")


class CannotRead(Check):
    def test_truncated(self):
        text = json.dumps([query(0.9, 0.8, exact_match="a")])
        for size in (0, 1, len(text) // 2, len(text) - 1):
            with self.subTest(size):
                self.invoke(2, text[:size], "Cannot read")

    def test_wrong_shape(self):
        for data in ({}, [], "null", "NaN", [None], [[]], [{}], [{"results": None}], [{"results": {}}],
                     [{"results": [0.9, 0.8]}], [{"results": [{"score": 0.9}, {"score": 0.8}]}],
                     [query(3, 2, ids=[None, "b"])], [query(3, 2, ids=[True, "b"])], [query(3, 2, query=1)],
                     [query(3, 2), "query"]):
            with self.subTest(data):
                self.invoke(2, data, "Cannot read")

    def test_repeated_key(self):
        self.invoke(2, '[{"results": [{"id": "a", "score": 1, "score": 3}, {"id": "b", "score": 2}]}]', "Cannot read")

    def test_deep_nesting(self):
        self.invoke(2, "[" * 200000, "Cannot read")

    def test_missing_or_binary_file(self):
        self.run_check(2, self.folder / "absent.json", messages=["Cannot read"])
        path = self.folder / "binary.json"
        path.write_bytes(b"\xff\xfe\x00")
        self.run_check(2, path, messages=["Cannot read"])


class Output(Check):
    def test_labels_cannot_forge_lines(self):
        output = self.invoke(1, [query(1, 2, ids=["a\nmixed: 9", "\u2028\x1b[2J"], query="q\nscores fall with rank: 7")])
        self.assertNotIn("\nmixed: 9", output)
        self.assertNotIn("\nscores fall with rank: 7", output)
        self.assertTrue(output.isascii())
        self.assertNotIn("\x1b", output)


class SavedFiles(Check):
    def test_faiss_from_llamaindex(self):
        self.run_check(1, HERE / "samples" / "faiss-l2.json", "--cutoff", "0.7",
                       messages=["scores rise with rank: 1\n", "keeps 3 of 5", "drops 2 of 5"])

    def test_sqlite_without_llamaindex(self):
        self.run_check(1, HERE / "samples" / "sqlite-fts5.json",
                       messages=["scores rise with rank: 3\n", "single lowest score: 3 of 3 queries"])

    def test_sqlite_example_still_gives_the_saved_scores(self):
        proc = subprocess.run([sys.executable, "-B", HERE / "sqlite_example.py"],
                              capture_output=True, text=True, timeout=30, check=False)
        if "no such module: fts5" in proc.stderr:
            self.skipTest("this Python's SQLite has no full-text search")
        saved = json.loads((HERE / "samples" / "sqlite-fts5.json").read_text("utf-8"))
        for new, old in zip(json.loads(proc.stdout), saved, strict=True):
            self.assertEqual([r["id"] for r in new["results"]], [r["id"] for r in old["results"]])
            for a, b in zip(new["results"], old["results"], strict=True):
                self.assertAlmostEqual(a["score"], b["score"])


if __name__ == "__main__":
    unittest.main()
