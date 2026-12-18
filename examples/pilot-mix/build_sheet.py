# /// script
# requires-python = ">=3.10"
# dependencies = ["xlsxwriter==3.3.6"]
# ///
"""Build the printable pilot exercise. Run with uv run build_sheet.py."""

from datetime import datetime
from pathlib import Path

import xlsxwriter


def build(output):
    with xlsxwriter.Workbook(output) as book:
        book.set_properties(
            {
                "author": "Hermes Labs",
                "title": "Did the pilot help?",
                "created": datetime(2026, 12, 18),
            }
        )
        sheet = book.add_worksheet("Pilot comparison")
        sheet.hide_gridlines(2)
        sheet.set_paper(1)
        sheet.set_margins(0.35, 0.35, 0.42, 0.42)
        sheet.center_horizontally()
        sheet.fit_to_pages(1, 1)
        sheet.set_tab_color("#066256")
        for i, width in enumerate([25, 13, 13, 13, 13, 17]):
            sheet.set_column(i, i, width)
        sheet.set_default_row(23)
        navy, teal, ink = "#18354A", "#056356", "#183044"
        pale, grey = "#E3F3EE", "#EDF2F6"

        def fmt(bg="white", color=ink, size=11, bold=False, **extra):
            return book.add_format(
                dict(
                    font_name="Calibri",
                    font_size=size,
                    font_color=color,
                    bg_color=bg,
                    bold=bold,
                    valign="vcenter",
                    indent=1,
                    **extra,
                )
            )

        def band(row, text, style, height=24):
            sheet.set_row(row - 1, height)
            sheet.merge_range(f"A{row}:F{row}", text, style)

        def header(row, labels):
            for col, title in enumerate(labels):
                sheet.write(row - 1, col, title, heading)

        heading = fmt(navy, "white", 10, True)
        section = fmt(teal, "white", 11, True)
        body = fmt(text_wrap=True)
        label = fmt(grey, bold=True)
        entry = fmt(
            "#FFF1CA",
            "#134CA1",
            12,
            True,
            locked=False,
            align="right",
            num_format="#,##0",
            border=1,
            border_color="#FFFFFF",
        )
        percent = fmt(grey, align="right", num_format="0.0%")
        band(
            1,
            "HERMES LABS      /      SERVICE EVALUATION      /      PILOT WORKSHEET",
            heading,
        )
        band(2, "Did the pilot help?", fmt(navy, "white", 23, True), 42)
        band(
            3,
            "Compare the share of requests resolved within 48 hours. Edit the yellow counts in C7 to D10. "
            "Save a fresh copy for each comparison.",
            body,
            38,
        )
        band(4, "01     Count requests by type at intake", section)
        band(
            5,
            "Include every request once. Wait 48 hours after the last arrival. Count cases still open at "
            "their deadline as late. An acknowledgement alone is not a resolution.",
            body,
            40,
        )
        header(6, ["Request type", "Period", "On time", "Late", "Total", "On time %"])
        examples = [
            ("Directory lookup", "Before", 18, 2),
            ("Case review", "Before", 48, 32),
            ("Directory lookup", "Pilot", 68, 12),
            ("Case review", "Pilot", 11, 9),
        ]
        for i, (kind, period, hits, late) in enumerate(examples, 7):
            sheet.write(f"A{i}", kind, label)
            sheet.write(f"B{i}", period, label)
            sheet.write(f"C{i}", hits, entry)
            sheet.write(f"D{i}", late, entry)
            sheet.write_formula(
                f"E{i}",
                f'=IFERROR(IF(AND(COUNT(C{i}:D{i})=2,MIN(C{i}:D{i})>=0,MAX(C{i}:D{i})<=1000000,INT(C{i})=C{i},INT(D{i})=D{i}),SUM(C{i}:D{i}),""),"")',
                fmt(grey, align="right", num_format="#,##0"),
                hits + late,
            )
            sheet.write_formula(
                f"F{i}",
                f'=IF(AND(ISNUMBER(E{i}),E{i}>0),C{i}/E{i},"")',
                percent,
                hits / (hits + late),
            )
        sheet.data_validation(
            "C7:D10",
            {
                "validate": "integer",
                "criteria": "between",
                "minimum": 0,
                "maximum": 1000000,
                "ignore_blank": False,
                "error_title": "Check this count",
                "error_message": "Use a whole number between 0 and 1,000,000.",
            },
        )
        ok = "All four groups have requests. Check the totals against intake records."
        band(11, "", fmt(pale, teal, 10, True, text_wrap=True), 32)
        sheet.write_formula(
            "A11",
            '=IF(COUNT(E7:E10)<4,"Paused. Enter eight whole counts from 0 to 1,000,000.",'
            f'IF(MIN(E7:E10)=0,"Paused. A group has no cases. Extend the observation period.","{ok}"))',
            fmt(pale, teal, 10, True, text_wrap=True),
            ok,
        )
        sheet.set_row(11, 8)
        band(13, "02     Compare the two periods", section)
        header(
            14, ["Request mix", "Before", "Pilot", "Change", "Weights", "Lookup share"]
        )
        delta = "+0.0;-0.0;0.0"
        for i, title, pilot, cache in [
            (15, "As observed", "(C9+C10)/(E9+E10)", 0.79),
            (16, "Earlier mix", "(F9*E7+F10*E8)/(E7+E8)", 0.61),
        ]:
            sheet.write(f"A{i}", title, label)
            for col, formula, default, pattern in [
                ("B", "(C7+C8)/(E7+E8)", 0.66, "0.0%"),
                ("C", pilot, cache, "0.0%"),
                ("D", f"(C{i}-B{i})*100", round((cache - 0.66) * 100), delta),
                ("E", "E9+E10" if i == 15 else "E7+E8", 100, "#,##0"),
                (
                    "F",
                    "E9/(E9+E10)" if i == 15 else "E7/(E7+E8)",
                    0.8 if i == 15 else 0.2,
                    "0.0%",
                ),
            ]:
                style = fmt(
                    pale if i == 16 else grey,
                    bold=True,
                    num_format=pattern,
                    align="right",
                )
                sheet.write_formula(
                    f"{col}{i}", f'=IF(COUNT(F7:F10)=4,{formula},"")', style, default
                )
        band(
            17,
            "Change is in percentage points. Small changes may round to zero. Weights show the total "
            "requests in the mix used for each pilot estimate.",
            fmt(size=10, text_wrap=True),
            35,
        )
        band(
            18,
            "The earlier mix applies each pilot rate to the original number of requests of that type. "
            "The result is an estimate. It cannot tell you what caused the change.",
            body,
            38,
        )
        band(19, "03     Decide what to investigate", section)
        band(
            20,
            "How did each request type change? Check whether the labels, staffing, difficulty or "
            "definition of resolution changed. Check a sample for correctness.",
            body,
            40,
        )
        band(21, "Try the example", label)
        band(
            22,
            "With the starting counts, the observed rate rises from 66% to 79%. At the earlier mix it falls "
            "to 61%. Move two pilot reviews from late to on time. The estimate rises to 69%.",
            body,
            43,
        )
        band(23, "Before you share a copy", label)
        band(
            24,
            "Use invented or approved aggregate counts. Keep names, case details and sensitive small groups "
            "out of shared copies. Formula protection prevents accidental edits only.",
            body,
            42,
        )
        band(
            25,
            "Hermes Labs     /     CC BY 4.0     /     Fictional help desk exercise",
            heading,
        )
        sheet.print_area("A1:F25")
        sheet.set_selection("C7")
        sheet.protect()


if __name__ == "__main__":
    build(Path(__file__).with_name("Pilot-comparison.xlsx"))
