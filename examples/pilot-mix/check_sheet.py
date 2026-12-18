# /// script
# requires-python = ">=3.10"
# dependencies = ["openpyxl==3.1.5", "xlsxwriter==3.3.6"]
# ///
"""Check the shipped workbook, then recalculate disposable copies with Calc."""

import math
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from openpyxl import load_workbook

from build_sheet import build

BOOK = Path(__file__).with_name("Pilot-comparison.xlsx")
INPUTS = [f"{col}{row}" for row in range(7, 11) for col in "CD"]
EXAMPLE = [18, 2, 48, 32, 68, 12, 11, 9]


def require(condition, detail):
    if not condition:
        raise ValueError(f"Workbook verification failed: {detail}")


def verify_source(folder):
    copy = folder / BOOK.name
    build(copy)
    with ZipFile(copy) as generated, ZipFile(BOOK) as shipped:
        require(
            set(generated.namelist()) == set(shipped.namelist()),
            "Different archive members",
        )
        for path in generated.namelist():
            data = shipped.read(path)
            require(data == generated.read(path), path)
            require(
                "vba" not in path.lower() and "externallinks" not in path.lower(),
                "Unexpected VBA or external-link component",
            )
            require(
                b'TargetMode="External"' not in data,
                "External relationship found",
            )
    sheet = load_workbook(BOOK).active
    require(sheet.protection.sheet, "Sheet protection missing")
    require(
        [cell.coordinate for row in sheet for cell in row if not cell.protection.locked]
        == INPUTS,
        "Only C7 to D10 may be editable",
    )
    require(
        [sheet[k].value for k in INPUTS] == EXAMPLE,
        "Unexpected starting counts",
    )
    require(
        len(sheet.data_validations.dataValidation) == 1,
        "Expected one count validation rule",
    )
    check_result(BOOK, (0.66, 0.79, 0.61))
    copy.unlink()


def check_result(path, expected):
    sheet = load_workbook(path, data_only=True).active
    if expected is None:
        require(sheet["A11"].value.startswith("Paused"), path)
        require(
            all((c.value in (None, "") for row in sheet["B15:F16"] for c in row)), path
        )
        return
    before, observed, adjusted = expected
    for i, pilot in enumerate((observed, adjusted), 15):
        for col, number in zip("BCD", (before, pilot, (pilot - before) * 100)):
            require(
                math.isclose(sheet[f"{col}{i}"].value, number, abs_tol=1e-10),
                (path, col, i),
            )


def recalculate(folder):
    cases = [
        (EXAMPLE, (0.66, 0.79, 0.61)),
        (EXAMPLE[:6] + [13, 7], (0.66, 0.81, 0.69)),
        ([0, 1, 0, 2, 1, 0, 2, 0], (0, 1, 1)),
        ([1, 2, 3, 1, 5, 1, 2, 6], (4 / 7, 7 / 14, 7 / 14)),
        ([1, 3, 1, 5, 2, 1, 1, 6], (0.2, 0.3, (4 * 2 / 3 + 6 / 7) / 10)),
    ]
    for value in (None, -1, 0.25, "two", 1000001):
        cases.append(([value] + EXAMPLE[1:], None))
    for i in range(0, 8, 2):
        cases.append((EXAMPLE[:i] + [0, 0] + EXAMPLE[i + 2 :], None))
    output = folder / "results"
    output.mkdir()
    for i, (counts, _) in enumerate(cases):
        book = load_workbook(BOOK)
        for cell, number in zip(INPUTS, counts):
            book.active[cell].value = number
        book.save(folder / f"{i}.xlsx")
    profile = (folder / "profile").as_uri()
    run(
        [
            "soffice",
            f"-env:UserInstallation={profile}",
            "--headless",
            "--convert-to",
            "xlsx",
            "--outdir",
            output,
            *folder.glob("*.xlsx"),
        ],
        check=True,
        timeout=60,
    )
    for i, (_, expected) in enumerate(cases):
        check_result(output / f"{i}.xlsx", expected)
    print(f"Rebuilt workbook matches. Checked {len(cases)} recalculated comparisons.")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        verify_source(Path(temp))
        recalculate(Path(temp))
