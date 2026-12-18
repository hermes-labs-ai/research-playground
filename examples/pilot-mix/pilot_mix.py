# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo==0.26.1"]
# ///

# Hermes Labs · CC BY 4.0
import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Did the pilot help?")


with app.setup:
    from fractions import Fraction

    import marimo as mo

    NAMES = ("Directory lookup", "Case review")


@app.cell(hide_code=True)
def _():
    mo.md("""
    # Did the pilot help?

    A help desk tried an AI assistant. In the week before the pilot, **66 of
    100** requests were resolved within 48 hours. During the pilot, **79 of
    100** were. Would you expand it?

    Lookups usually finish sooner than case reviews. Count each request once,
    by its type at intake. Wait 48 hours after the last arrival. Requests still
    open at their deadline count as late. A first reply alone does not count.

    **Try it.** These counts are invented. Change the pilot's case reviews
    from 11 on time and 9 late to 13 and 7. Watch the last row of the table.
    Use fictional counts only.
    """)
    return


@app.cell(hide_code=True)
def _():
    _defaults = ((18, 2), (48, 32), (68, 12), (11, 9))
    _labels = [f"{period} · {kind}" for period in ("Before", "Pilot") for kind in NAMES]
    counts = mo.ui.array(
        [
            mo.ui.number(start=0, stop=1000000, step=1, value=n, label=label)
            for pair in _defaults
            for n, label in zip(pair, ("On time", "Late"))
        ]
    )
    mo.vstack(
        [
            mo.hstack(
                [mo.md(f"**{label}**"), counts[2 * i], counts[2 * i + 1]],
                align="center",
                wrap=True,
            )
            for i, label in enumerate(_labels)
        ]
    )
    return (counts,)


@app.cell(hide_code=True)
def _(counts):
    mo.md(render(counts.value))
    return


@app.cell(hide_code=True)
def _():
    mo.md("""
    ### What changed in the original example?

    Lookups went from 20% to 80% of requests. On-time rates fell from 90%
    to 85% for lookups and from 60% to 55% for reviews. With the earlier mix,
    the pilot rates imply 17 timely lookups and 44 timely reviews per 100
    requests. That's 61 in total, five fewer than before.

    **Before expanding the pilot**, check that the intake labels stayed the
    same. Compare staffing, outages and difficulty within each type. This
    calculation adjusts for one difference in workload. It cannot establish
    what the assistant caused or whether the resolutions were correct.

    [Keep an editable copy for a team review](https://github.com/hermes-labs-ai/research-replay-labs/tree/main/examples/pilot-mix#use-it-with-a-team).
    The spreadsheet starts with the original example. Your edits stay here.
    """)
    return


@app.function
def compare(values):
    """Four (on time, late) pairs in period-major order."""
    if len(values) != 8 or any(type(n) is not int or n < 0 for n in values):
        raise ValueError("Enter eight nonnegative whole counts.")
    totals = [a + b for a, b in zip(values[::2], values[1::2])]
    if not all(totals):
        raise ValueError(
            "Comparison paused. At least one group has no requests. "
            "A missing rate cannot be treated as zero. Check the counts "
            "or extend the observation period."
        )
    rates = [Fraction(n, t) for n, t in zip(values[::2], totals)]
    before = Fraction(values[0] + values[2], sum(totals[:2]))
    observed = Fraction(values[4] + values[6], sum(totals[2:]))
    adjusted = sum(t * r for t, r in zip(totals[:2], rates[2:])) / sum(totals[:2])
    return [(rates[0], rates[2]), (rates[1], rates[3]), (before, observed), (before, adjusted)]


@app.function
def change(delta):
    if delta == 0:
        return "0"
    if abs(delta) < Fraction(1, 1000):
        return "up <0.1" if delta > 0 else "down <0.1"
    return f"{float(delta * 100):+.1f}"


@app.function
def render(values):
    try:
        rows = compare(values)
    except ValueError as error:
        return f"**{error}**"
    raw = rows[2][1] - rows[2][0]
    fixed = rows[3][1] - rows[3][0]
    headline = (
        "The direction reverses at the earlier mix"
        if raw * fixed < 0
        else "No change at the earlier mix"
        if fixed == 0
        else "More on time at the earlier mix"
        if fixed > 0
        else "Fewer on time at the earlier mix"
    )
    lines = [
        f"## {headline}",
        "",
        "| On time | Before | Pilot | Change (points) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, (old, new) in zip((*NAMES, "As observed", "**Earlier mix**"), rows):
        lines.append(
            f"| {label} | {float(old):.1%} | {float(new):.1%} | {change(new - old)} |"
        )
    lines += [
        "",
        "The last row applies the pilot rates to the earlier shares of lookups "
        "and reviews. Changes are in percentage points, calculated before rounding.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    app.run()
