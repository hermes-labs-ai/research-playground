"""Test check.py offline. stand_in/ takes the place of pandas and datasets."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "samples"
CLEAN = "id,text,label\nt1,refund please,billing\nt2,app crashes,bug\n"
FIX = "--index-col-false"


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, data, name="data.csv"):
        path = self.folder / name
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def run_check(self, code, *args, messages=(), modules=HERE / "stand_in", **env):
        proc = subprocess.run([sys.executable, "-B", HERE / "check.py", *args], capture_output=True, text=True,
                              timeout=60, check=False, env={**os.environ, "PYTHONPATH": str(modules), **env})
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, code, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn("unchanged", output)
        for text in messages:
            self.assertIn(text, output)
        if code == 0:
            self.assertIn("columns aligned", output.lower())
        if code != 1:
            self.assertNotIn("What to do", output)
            self.assertNotIn("epair", output)
        return output

    def both(self, code, data, *messages, options=()):
        """Expect the same result from both loaders."""
        path = data if isinstance(data, Path) else self.write(data)
        for loader in ("datasets", "pandas"):
            with self.subTest(loader=loader):
                self.run_check(code, path, "--loader", loader, *options, messages=messages)

    def undecided(self, data, *messages):
        for options in ((), (FIX,)):
            self.both(2, data, "Cannot decide", *messages, options=options)


class Aligned(Check):
    def test_clean_file(self):
        self.both(0, SAMPLES / "clean.csv")
        self.both(0, SAMPLES / "clean.csv", options=[FIX])

    def test_quoted_commas_line_breaks_and_header(self):
        self.both(0, '"id","text, or note",label\nt1,"refund, today",a\nt2,"two\nlines, ""quoted""",b\n')

    def test_type_changes_are_ignored(self):
        self.both(0, "id,text,n\n007,NA,1.50\n008,x,\n")

    def test_byte_order_mark_blank_lines_and_crlf(self):
        self.both(0, "\ufeff\r\nid,text\r\n\r\nt1,a\r\n\r\nt2,b\r\n")

    def test_trailing_commas_with_index_col_false(self):
        for name in ("trailing-commas.csv", "numbered.csv"):
            self.both(0, SAMPLES / name, options=[FIX])

    def test_long_cell(self):
        self.both(0, f"id,text\nt1,{'x' * 200_000}\n")


class NotAligned(Check):
    def test_trailing_commas(self):
        self.both(1, SAMPLES / "trailing-commas.csv", "Rows wider than the header: 3 (first: data row 1)",
                  "Columns not aligned: 3 of 3", "id: 3 of 3 rows differ. 3 hold the next column's value",
                  "label: 3 of 3 rows differ. 3 hold the next column's value", "What to do: load with index_col=False")

    def test_consecutive_ids_leave_no_index_column(self):
        output = self.run_check(1, SAMPLES / "numbered.csv")
        self.assertNotIn("__index_level_0__", output)
        self.assertIn("__index_level_0__", self.run_check(1, SAMPLES / "trailing-commas.csv"))

    def test_stray_comma_in_the_first_row(self):
        self.both(1, SAMPLES / "stray-comma.csv", "Rows wider than the header: 1", "Columns not aligned: 3 of 3",
                  "id: 3 of 3 rows differ", "What to do: repair the file", "would cut")
        self.both(1, SAMPLES / "stray-comma.csv", "Columns not aligned: 0 of 3", "1 row has text beyond the last header",
                  "What to do: repair the file", options=[FIX])

    def test_empty_extra_field_in_the_first_row_only(self):
        for options, code in (((), 1), ((FIX,), 0)):
            self.both(code, "a,b\n1,2,\n3,4\n", "Only 1 of 2 rows is wider", options=options)

    def test_a_split_value_can_leave_an_empty_extra_field(self):
        # In the second file every row ends in a comma, and one row has a stray comma as well.
        for data in ("id,text,note\nt1,hello, world,\nt2,bye,\n", "id,text,note\nt1,hello, world,,\nt2,bye,,\n"):
            self.both(1, data, "Only 1 of 2 rows is wider", "What to do: check that row first",
                      "If a comma split a value, repair the file")
            self.both(0, data, "Only 1 of 2 rows is wider", options=[FIX])

    def test_two_extra_fields(self):
        self.both(1, "a,b,c\nx,y,z,,\nu,v,w,,\n", "a: 2 of 2 rows differ. 2 hold the value 2 columns to the right",
                  "What to do: load with index_col=False")
        self.both(1, "a,b,c\nx,y,z,,late\nu,v,w,\n", "What to do: repair the file")

    def test_equal_neighbours(self):
        self.both(1, "a,b,c\nx,x,x,\ny,y,y,\n", "Columns not aligned: 1 of 3", "c: 2 of 2 rows differ")

    def test_byte_order_mark(self):
        self.both(1, "\ufeffa,b\nx,y,\n", "Columns not aligned: 2 of 2")

    def test_a_column_name_cannot_forge_a_line(self):
        output = self.run_check(1, self.write('"a\nColumns aligned: all",b\nx,y,\n'))
        self.assertNotIn("\nColumns aligned", output)

    def test_cells_are_not_printed(self):
        output = self.run_check(1, SAMPLES / "stray-comma.csv")
        for cell in ("t1", "refund", "today", "billing", "crashes", "praise"):
            self.assertNotIn(cell, output)


class UnnamedRowLabels(Check):
    """The header may leave out the name of a row-label column. pandas then loads the file as intended."""

    def test_no_fault_is_asserted(self):
        for data in ("a,b,c\n4,apple,bat,5.7\n8,orange,cow,10\n",  # the example in the pandas user guide
                     '"x","y"\n"r1",1,2\n"r2",3,4\n',  # R: write.table(sep=",")
                     '"x","y"\n"1",5,\n"2",3,4\n'):  # numbered rows and an empty last cell
            for options in ((), (FIX,)):
                self.both(1, data, "Every row has 1 more field than the header", "What to do: check the first field",
                          "If it is a row label", "the default load is right", "Otherwise repair the file", "would cut",
                          options=options)
                for loader in ("datasets", "pandas"):
                    output = self.run_check(1, self.write(data), "--loader", loader, *options)
                    self.assertNotIn("Columns not aligned:", output)
                    self.assertNotIn("What to do: repair", output)

    def test_two_row_labels(self):
        self.both(1, "x,y\na,r1,1,2\nb,r2,3,4\n", "Every row has 2 more fields than the header",
                  "What to do: check the first 2 fields", "If they are row labels")


class Undecided(Check):
    def test_semicolon_file(self):
        self.undecided(CLEAN.replace(",", ";"), "fewer than two")

    def test_semicolon_file_with_decimal_commas(self):
        self.undecided("id;price\n1;2,50\n2;3,75\n", "fewer than two")
        self.undecided("id;price, EUR;text\n1;2,50;a\n2;3,75;b\n", "semicolon")

    def test_tab_file(self):
        self.undecided(CLEAN.replace(",", "\t"), "fewer than two")
        self.undecided("id\tcity, state\tlabel\n1\ta, b\tx\n", "tab")

    def test_pipe_file(self):
        self.undecided(CLEAN.replace(",", "|"), "fewer than two")
        self.undecided("id|city, state|label\n1|a, b|x\n", "pipe")

    def test_caret_and_control_a_files(self):
        for mark, name in (("^", "caret"), ("\x01", "Control-A")):
            self.undecided(CLEAN.replace(",", mark), "fewer than two")
            for row in ("1^a, b^x\n", "1^a, b^x, y\n"):
                self.undecided(("id^city, state^label\n" + row).replace("^", mark), name)

    def test_short_row(self):
        self.undecided("a,b,c\n1,2\n3,4,5\n", "shorter than the header")
        self.undecided("a,b,c\n1,2,3,\n3,4\n", "shorter than the header")

    def test_not_utf8(self):
        self.undecided("id,text\n1,caf\u00e9,\n".encode("cp1252"), "UTF-8")
        self.undecided("id,text\n1,a\n".encode("utf-16"), "UTF-8")

    def test_header_names(self):
        self.undecided("a,b,a\n1,2,3,\n", "repeated")
        self.undecided("a,b,\n1,2,\n", "empty")
        self.undecided("a, \n1,2,\n", "empty")

    def test_csv_error(self):
        self.undecided('a,b\n1,"2\n3,4\n', "csv module")
        self.undecided('a,b\n1,"2"3\n', "csv module")

    def test_no_data_rows(self):
        self.undecided("", "no data rows")
        self.undecided("a,b\n\n", "no data rows")

    def test_extra_comma_in_a_later_row(self):
        self.undecided("a,b\n1,2\n3,4,5\n", "Rows wider than the header: 1 (first: data row 2)", "ParserError")

    def test_more_than_one_file(self):
        self.run_check(2, SAMPLES / "clean.csv", SAMPLES / "clean.csv", messages=["Cannot decide", "one file"])

    def test_missing_file_or_folder(self):
        for path in (self.folder / "absent.csv", self.folder):
            self.run_check(2, path, messages=["Cannot decide"])

    def test_different_row_count(self):
        self.run_check(2, SAMPLES / "clean.csv", messages=["Cannot decide", "3 data rows", "2 rows"],
                       STAND_IN_DROPS_A_ROW="1")

    def test_row_labels_taken_from_equal_cells(self):
        # Every cell is missing, so a shift changes nothing that can be compared.
        self.both(2, "a,b\nNA,NA,\nNA,NA,\n", "Cannot decide", "row labels")


class MissingLibrary(Check):
    def test_missing_library(self):
        for loader in ("datasets", "pandas"):
            with self.subTest(loader):
                # Hides an installed copy too.
                self.write(f"raise ModuleNotFoundError('No module named {loader}')\n", f"{loader}.py")
                output = self.run_check(2, SAMPLES / "trailing-commas.csv", "--loader", loader, modules=self.folder,
                                        messages=["The check could not run", f"import {loader}"])
                self.assertNotIn("nothing was loaded silently", output)


class SameValue(unittest.TestCase):
    def test_same(self):
        from check import same
        for source, value in (("007", 7), ("007", "7"), ("7", 7.0), ("7", "7.0"), ("1.50", 1.5), ("NA", None),
                              ("", float("nan")), ("TRUE", True), ("true", "True"), ("x", "x"), ("NA", "NA"),
                              ("0.1234567890123456789", 0.12345678901234568), ("12345678901234567", 1.2345678901234568e16)):
            with self.subTest(source=source, value=value):
                self.assertTrue(same(source, value))
        for source, value in (("x", None), ("0", None), ("", "x"), ("7", 8), ("x", "X"), ("1", True), ("0", ""),
                              ("12345678901234567", 12345678901234568), ("NA", "x"), ("sNaN", 1), ("x", 7)):
            with self.subTest(source=source, value=value):
                self.assertFalse(same(source, value))


if __name__ == "__main__":
    unittest.main()
