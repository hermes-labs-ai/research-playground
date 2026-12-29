"""Offline stand-in for the parts of pandas that check.py uses.

It copies what pandas 3.1.2 does when the first data row is wider than the
header. replay.py runs the real library.
"""
import csv
import os

MISSING = {"", "NA", "NULL", "NaN", "None"}


class ParserError(ValueError):
    pass


class Column(list):
    def tolist(self):
        return list(self)


class DataFrame:
    def __init__(self, columns, data, index):
        self.columns, self.data, self.index = columns, data, index

    def __len__(self):
        return len(self.index)

    def __getitem__(self, name):
        return Column(self.data[name])


def typed(cells):
    """Give a whole column one type, as pandas does. Missing cells become NaN."""
    for kind in (int, float, str):
        try:
            return [float("nan") if cell in MISSING else kind(cell) for cell in cells]
        except ValueError:
            pass


def read_csv(path, index_col=None):
    with open(path, encoding="utf-8-sig", newline="") as f:
        header, *rows = [row for row in csv.reader(f) if row]
    width = max(len(header), len(rows[0]))
    for row in rows:
        if len(row) > width:
            raise ParserError(f"Expected {width} fields, saw {len(row)}")
        row += [""] * (width - len(row))
    if os.environ.get("STAND_IN_DROPS_A_ROW"):
        rows.pop()
    labels = 0 if index_col is False else width - len(header)
    data = {name: typed([row[labels + i] for row in rows]) for i, name in enumerate(header)}
    index = list(zip(*(typed([row[i] for row in rows]) for i in range(labels)))) or range(len(rows))
    return DataFrame(header, data, [label[0] for label in index] if labels == 1 else index)
