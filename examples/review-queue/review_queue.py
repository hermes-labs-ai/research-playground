# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "marimo==0.26.1",
# ]
# ///

# Run it on your own computer at no cost. With uv installed, use
#
#     uvx marimo@0.26.1 run --sandbox review_queue.py
#
# Swap "run" for "edit" to see and change the code.
# Hermes Labs, CC BY 4.0.

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Who waits on Friday?")

with app.setup:
    import marimo as mo

    DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
    WEEKLY_TICKETS = 20


@app.cell(hide_code=True)
def _():
    mo.md("""
    # Who waits on Friday?

    You lead a support team. Over five days, 20 tickets are flagged for a person
    to read. Your reviewer has 30 minutes a day and each review takes 6 minutes.
    At the starting settings, that gives you 25 slots for 20 tickets.

    Predict how many tickets are left on Friday if four arrive each day. Then
    predict again for a week when all 20 arrive on Friday.
    """)
    return


@app.cell(hide_code=True)
def _():
    minutes_each = mo.ui.slider(
        1, 15, value=6, show_value=True, label="Minutes per review"
    )
    daily_minutes = mo.ui.slider(
        0, 120, value=30, show_value=True, label="Staffed minutes per day"
    )
    starting_backlog = mo.ui.slider(
        0, 20, value=0, show_value=True, label="Tickets already waiting on Monday"
    )
    friday_share = mo.ui.slider(
        0,
        100,
        step=20,
        value=100,
        show_value=True,
        label="Late week, percent of tickets arriving on Friday",
    )
    mo.vstack([minutes_each, daily_minutes, starting_backlog, friday_share])
    return daily_minutes, friday_share, minutes_each, starting_backlog


@app.cell(hide_code=True)
def _(daily_minutes, friday_share, minutes_each, starting_backlog):
    _settings = (daily_minutes.value, minutes_each.value, starting_backlog.value)
    steady = plan_week((4, 4, 4, 4, 4), *_settings)
    late = plan_week(late_arrivals(WEEKLY_TICKETS, friday_share.value), *_settings)

    _headline = headline(steady, late)

    mo.md(
        "\n\n".join(
            [
                f"## {_headline}",
                summary_table(steady, late),
                "### Steady week, four arrive each day",
                daily_table(steady),
                f"### Late week, {friday_share.value}% arrive on Friday",
                daily_table(late),
            ]
        )
    )
    return


@app.cell(hide_code=True)
def _():
    mo.md("""
    ## Why spare time disappears

    A quiet Monday cannot review a ticket that arrives on Friday. Unused reviews
    expire at the end of each day, while unfinished tickets carry forward. The
    weekly total adds up both kinds of day and hides the difference.

    Each day's tickets arrive before the shift starts, and only whole reviews
    count. A 32-minute shift still fits five 6-minute reviews. If Friday runs
    longer, its 2 leftover minutes go toward the sixth.

    **Try this.** Return to the starting settings and note the extra Friday
    minutes. Then raise the daily minutes until the late week clears. Which
    change costs less time?
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.accordion(
        {
            "Check your answer": mo.md("""
            The late week clears at 120 minutes a day, which adds 450 minutes
            across the week. Adding 90 minutes on Friday alone also clears it.
            """)
        }
    )
    return


@app.cell(hide_code=True)
def _():
    mo.md("""
    ## What sits outside this queue

    All counts here are invented, and no model or detection runs. Our open-source prompt injection screener Little Canary has
    structural checks that can flag a ticket that only quotes an instruction, so a
    flag still needs a reader. A screening error gives no result. Keep errors
    separate for retry, and add a ticket to this queue only if its retry is flagged.

    To see a quoted instruction get flagged, try the
    [four-case Python exercise](https://gist.github.com/roli-lpci/ce9a22a1de50831bc68ac70b321df4cd).
    """)
    return


@app.function
def plan_week(arrivals, daily_minutes, minutes_each, starting_backlog=0):
    """Carry unfinished tickets forward and let unused review time expire.

    Arrivals are whole tickets available before each day's shift. Only whole
    reviews count. Extra minutes extend the last shift, so minutes left over
    in that shift count toward the next review.
    """
    if not arrivals or min(arrivals) < 0:
        raise ValueError("Expected at least one day of nonnegative arrivals")
    if minutes_each <= 0 or daily_minutes < 0 or starting_backlog < 0:
        raise ValueError("Expected a positive review time and nonnegative inputs")

    capacity = daily_minutes // minutes_each
    left = starting_backlog
    days = []
    for new in arrivals:
        waiting = left + new
        reviewed = min(waiting, capacity)
        left = waiting - reviewed
        days.append(
            {
                "new": new,
                "waiting": waiting,
                "reviewed": reviewed,
                "unused": capacity - reviewed,
                "left": left,
            }
        )

    return {
        "days": days,
        "slack": capacity * len(arrivals) - starting_backlog - sum(arrivals),
        "left": left,
        "peak": max(day["left"] for day in days),
        "extra_minutes": waiting * minutes_each - daily_minutes if left else 0,
    }


@app.function
def late_arrivals(total, friday_percent):
    """Put a share on Friday and spread the rest over Monday to Thursday."""
    friday = total * friday_percent // 100
    each, remainder = divmod(total - friday, 4)
    return tuple(each + (day < remainder) for day in range(4)) + (friday,)


@app.function
def count(number, noun):
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


@app.function
def headline(steady, late):
    if steady["slack"] < 0:
        return (
            f"The week is {count(-steady['slack'], 'review')} short, "
            "so tickets carry over however they arrive."
        )
    if steady["left"] or late["left"]:
        return (
            "Both weeks have enough total capacity. "
            f"The steady week carries {count(steady['left'], 'ticket')} past Friday "
            f"and the late week carries {count(late['left'], 'ticket')}."
        )
    return "Both weeks finish with an empty queue."


@app.function
def summary_table(steady, late):
    def slack(plan):
        if plan["slack"] < 0:
            return f"{count(-plan['slack'], 'review')} short"
        return f"{count(plan['slack'], 'review')} spare"

    rows = [
        ("Weekly slack", slack(steady), slack(late)),
        ("Tickets left after Friday", steady["left"], late["left"]),
        ("Largest end-of-day queue", steady["peak"], late["peak"]),
        (
            "Extra Friday minutes to finish",
            steady["extra_minutes"],
            late["extra_minutes"],
        ),
    ]
    lines = ["| Result | Steady week | Late week |", "| --- | ---: | ---: |"]
    lines += [f"| {name} | {first} | {second} |" for name, first, second in rows]
    return "\n".join(lines)


@app.function
def daily_table(plan):
    lines = [
        "| Day | New | To review | Reviewed | Unused reviews | Left at close |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, day in zip(DAYS, plan["days"]):
        lines.append(
            f"| {name} | {day['new']} | {day['waiting']} | {day['reviewed']} "
            f"| {day['unused']} | {day['left']} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    app.run()
