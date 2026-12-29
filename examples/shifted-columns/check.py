"""Check that a CSV loader kept every column under its own name."""
import argparse
import csv
import io
import math
import os
import sys
import tempfile
import warnings
from decimal import Decimal, InvalidOperation
from importlib import import_module
from pathlib import Path

# The cells pandas reads as missing by default.
MISSING = {"", " ", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan", "1.#IND", "1.#QNAN", "<NA>",
           "N/A", "NA", "NULL", "NaN", "None", "n/a", "nan", "null"}
OTHER_DELIMITERS = {";": "semicolon", "\t": "tab", "|": "pipe", "^": "caret", "\x01": "Control-A"}
FIX = "index_col=False"


class CannotDecide(Exception):
    """There is no answer for this file."""


def require(ok, problem):
    if not ok:
        raise CannotDecide(problem)


def read_source(raw):
    """Return the header and the data rows as the csv module sees them."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CannotDecide("the file is not UTF-8 text") from None
    csv.field_size_limit(2**31 - 1)
    try:
        rows = [row for row in csv.reader(io.StringIO(text, newline=""), strict=True) if row]
    except csv.Error as error:
        raise CannotDecide(f"Python's csv module cannot parse the file ({error})") from None
    require(len(rows) > 1, "the file has no data rows")
    header, *rows = rows
    require(len(header) > 1, "the header has fewer than two comma-separated fields")
    for mark, name in OTHER_DELIMITERS.items():
        require(mark not in "".join(header), f"the header contains a {name}, so the delimiter may not be a comma")
    require(all(name.strip() for name in header), "a header name is empty")
    require(len(set(header)) == len(header), "a header name is repeated")
    for number, row in enumerate(rows, 1):
        require(len(row) >= len(header), f"data row {number} is shorter than the header")
    return header, rows


def load(library, loader, raw, options):
    """Load a private copy of the file. Return its columns, including any row labels."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder, "data.csv")
        path.write_bytes(raw)
        if loader == "datasets":
            data = library.load_dataset("csv", data_files=str(path), split="train",
                                        cache_dir=str(Path(folder, "cache")), **options)
            return {name: data[name][:] for name in data.column_names}
        frame = library.read_csv(path, **options)
        columns = {name: frame[name].tolist() for name in frame.columns}
        if list(frame.index) != list(range(len(frame))):
            columns["the pandas index"] = list(frame.index)
        return columns


def same(source, value):
    """Compare a source cell with a loaded value and ignore a change of type."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return source in MISSING
    text = str(value)
    if text == source:
        return True
    try:
        a, b = Decimal(source), Decimal(text)
        return a == b or ("." in text or "e" in text) and math.isclose(a, b, rel_tol=1e-12)
    except InvalidOperation:
        return source.lower() == text.lower() in ("true", "false")


def compare(header, rows, columns, shift):
    """Return {name: (differing rows, how many of them hold the value `shift` columns to the right)}."""
    found = {}
    for i, name in enumerate(header):
        differ = [(row, value) for row, value in zip(rows, columns[name]) if not same(row[i], value)]
        if differ:
            moved = sum(same(row[i + shift] if i + shift < len(row) else "", value) for row, value in differ)
            found[name] = len(differ), moved
    return found


def shown(name):
    """Keep line breaks and control codes in a column name from changing the report."""
    return name if name.isprintable() else repr(name)


def check(raw, loader, index_col_false):
    """Print the facts and return the exit code."""
    header, rows = read_source(raw)
    try:
        library = import_module(loader)
    except ImportError as error:
        print(f"The check could not run: this Python cannot import {loader} ({type(error).__name__}). "
              "The file was not loaded, so this says nothing about it.", file=sys.stderr)
        return 2

    wide = [n for n, row in enumerate(rows, 1) if len(row) > len(header)]
    text = sum(any(cell.strip() for cell in row[len(header):]) for row in rows)
    narrowest = min(map(len, rows))
    uneven = sum(len(row) > narrowest for row in rows)
    # Equally wide rows with text at the end can be a file whose header leaves out the name of its row labels.
    labels = narrowest - len(header) if text and not uneven else 0
    print(f"Header fields: {len(header)}. Data rows: {len(rows)}. Rows wider than the header: {len(wide)}"
          + (f" (first: data row {wide[0]})." if wide else "."))
    try:
        columns = load(library, loader, raw, {"index_col": False} if index_col_false else {})
    except Exception as error:  # any loader failure leaves nothing to compare
        raise CannotDecide(f"{loader} stopped with {type(error.__cause__ or error).__name__}") from None
    require(set(header) <= set(columns), "the loaded data has other column names")
    loaded = len(columns[header[0]])
    require(loaded == len(rows), f"the file has {len(rows)} data rows and {loader} returned {loaded} rows")

    shift = max(len(rows[0]) - len(header), 1)
    found = compare(header, rows, columns, shift)
    extra = [name for name in columns if name not in header]
    if not found and not text:
        require(not extra, f"no cell differs, but {loader} took some fields as row labels")
        print(f"Columns aligned: all {len(header)} match the file in every row. Changes of type, such as 007 to 7, "
              "are not reported.")
    else:
        condition = " if the first name belongs to the first field" if labels else ""
        print(f"Columns not aligned{condition}: {len(found)} of {len(header)}")
    place = "the next column's value" if shift == 1 else f"the value {shift} columns to the right"
    for name, (differ, moved) in found.items():
        print(f"  {shown(name)}: {differ} of {len(rows)} rows differ. {moved} hold {place}.")
    if extra:
        print(f"Row labels made from the leading fields: {', '.join(extra)}")
    if text:
        print(f"{'1 row has' if text == 1 else f'{text} rows have'} text beyond the last header.")
    if uneven:
        print(f"Only {uneven} of {len(rows)} rows {'is' if uneven == 1 else 'are'} wider than the narrowest row. Look "
              "there for a stray comma: it moves the rest of its row, even when the extra field is empty.")
    if labels:
        fields, first, they_are, them = (("field", "first field", "it is a row label", "it") if labels == 1 else
                                         ("fields", f"first {labels} fields", "they are row labels", "them"))
        print(f"Every row has {labels} more {fields} than the header.")
        print(f"What to do: check the {first}. If {they_are}, as in files from R's write.table, the default load is "
              f"right and the header only lacks a name for {them}. Otherwise repair the file. {FIX} would cut text off.")
    elif text:
        print(f"What to do: repair the file. {FIX} would cut that text off.")
    elif found and uneven and not index_col_false:
        rows_, they = ("that row", "it only ends") if uneven == 1 else ("those rows", "they only end")
        print(f"What to do: check {rows_} first. If {they} in extra commas, load with {FIX}. "
              "If a comma split a value, repair the file.")
    elif found and wide and not index_col_false:
        print(f"What to do: load with {FIX}. Every extra field is empty.")
    elif found:
        print("What to do: compare a differing row by hand. Extra fields do not explain this.")
    return 1 if found or text else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="+", help="one comma-separated UTF-8 file with a header")
    parser.add_argument("--loader", choices=("datasets", "pandas"), default="datasets")
    parser.add_argument("--index-col-false", action="store_true", help=f"load with {FIX}")
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", HF_DATASETS_DISABLE_PROGRESS_BARS="1", DATASETS_VERBOSITY="critical")
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        require(len(args.file) == 1, "give one file at a time")
        return check(Path(args.file[0]).read_bytes(), args.loader, args.index_col_false)
    except OSError as error:
        print(f"Cannot decide: the file cannot be read ({error.strerror}).", file=sys.stderr)
    except CannotDecide as reason:
        print(f"Cannot decide: {reason}.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
