"""Test the replay's verdict without LlamaIndex, Faiss or Qdrant."""
import contextlib
import copy
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import replay

HERE = Path(__file__).resolve().parent


class Verdict(unittest.TestCase):
    def run_with(self, stores, fusion):
        output = io.StringIO()
        with (mock.patch.object(replay, "observe", return_value=(stores, fusion)),
              mock.patch.object(replay, "versions", return_value="test"), contextlib.redirect_stdout(output)):
            return replay.main(), output.getvalue()

    def setUp(self):
        self.stores, self.fusion = copy.deepcopy(replay.STORES), copy.deepcopy(replay.FUSION)

    def test_expected_tables(self):
        code, output = self.run_with(self.stores, self.fusion)
        self.assertEqual(code, 0, output)
        self.assertIn("\nREPRODUCED", output)

    def test_any_changed_cell(self):
        for table in ("stores", "fusion"):
            for row, cells in getattr(replay, table.upper()).items():
                for position in range(len(cells)):
                    changed = copy.deepcopy(getattr(self, table))
                    changed[row] = [*cells[:position], list(cells[position])[::-1], *cells[position + 1:]]
                    with self.subTest(row=row, position=position):
                        code, output = self.run_with(**{"stores": self.stores, "fusion": self.fusion, table: changed})
                        self.assertEqual(code, 1, output)
                        self.assertIn("\nNOT REPRODUCED", output)

    def test_missing_row(self):
        for table in (self.stores, self.fusion):
            row = next(iter(table))
            cells = table.pop(row)
            self.assertEqual(self.run_with(self.stores, self.fusion)[0], 1)
            table[row] = cells

    def test_could_not_run(self):
        for error in (ImportError("No module named 'faiss'"), TypeError("changed signature")):
            with (self.subTest(error), mock.patch.object(replay, "observe", side_effect=error),
                  mock.patch.object(replay, "versions", return_value="test"),
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as output):
                self.assertEqual(replay.main(), 2)
                self.assertIn("Could not run", output.getvalue())

    def test_saved_file_has_the_scores_in_the_table(self):
        saved = json.loads((HERE / "samples" / "faiss-l2.json").read_text("utf-8"))
        scores = [round(result["score"], 3) for result in saved[0]["results"]]
        self.assertEqual(scores, list(replay.STORES["Faiss IndexFlatL2"][0]))


if __name__ == "__main__":
    unittest.main()
