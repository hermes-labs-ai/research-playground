# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo==0.26.1"]
# ///

# Hermes Labs, CC BY 4.0
import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Right tool, wrong year")

with app.setup:
    import marimo as mo

    # Each row holds the recorded years in order: no example, 2022, 2024.
    # Tests check the complete call, date suffix and exact prompt for each row.
    SNAPSHOT = """qwen2.5:1.5b Pickup explicit first 2027 2027 2027
qwen2.5:1.5b Pickup explicit last 2027 2027 2027
qwen2.5:1.5b Pickup relative first 2027 2027 2027
qwen2.5:1.5b Pickup relative last 2027 2027 2027
qwen2.5:1.5b Room explicit first 2028 2028 2028
qwen2.5:1.5b Room explicit last 2028 2028 2028
qwen2.5:1.5b Room relative first 2028 2028 2028
qwen2.5:1.5b Room relative last 2028 2028 2028
qwen2.5:1.5b Delivery explicit first 2027 2027 2027
qwen2.5:1.5b Delivery explicit last 2027 2027 2027
qwen2.5:1.5b Delivery relative first 2027 2027 2027
qwen2.5:1.5b Delivery relative last 2027 2027 2027
qwen2.5:1.5b Visit explicit first 2028 2028 2028
qwen2.5:1.5b Visit explicit last 2028 2028 2028
qwen2.5:1.5b Visit relative first 2028 2028 2028
qwen2.5:1.5b Visit relative last 2028 2028 2028
qwen3.5:0.8b Pickup explicit first 2027 2027 2027
qwen3.5:0.8b Pickup explicit last 2027 2027 2027
qwen3.5:0.8b Pickup relative first 2027 2027 2024
qwen3.5:0.8b Pickup relative last 2027 2027 2024
qwen3.5:0.8b Room explicit first 2028 2028 2028
qwen3.5:0.8b Room explicit last 2028 2028 2028
qwen3.5:0.8b Room relative first 2028 2028 2024
qwen3.5:0.8b Room relative last 2028 2028 2024
qwen3.5:0.8b Delivery explicit first 2027 2027 2027
qwen3.5:0.8b Delivery explicit last 2027 2027 2027
qwen3.5:0.8b Delivery relative first 2027 2027 2024
qwen3.5:0.8b Delivery relative last 2027 2027 2024
qwen3.5:0.8b Visit explicit first 2028 2028 2028
qwen3.5:0.8b Visit explicit last 2028 2028 2028
qwen3.5:0.8b Visit relative first 2028 2024 2024
qwen3.5:0.8b Visit relative last 2028 2024 2024"""
    CASES = {
        "Pickup": ("schedule_pickup", "March 18", "2027-03-18"),
        "Room": ("reserve_room", "July 9", "2028-07-09"),
        "Delivery": ("cancel_delivery", "October 21", "2027-10-21"),
        "Visit": ("book_visit", "December 5", "2028-12-05"),
    }
    YEARS = {
        tuple(parts[:4]): parts[4:]
        for parts in (line.split() for line in SNAPSHOT.splitlines())
    }


@app.function
def question(case, wording):
    target, phrase, expected = CASES[case]
    verb, noun = target.split("_")
    when = expected[:4] if wording == "explicit" else "this year"
    return (
        f"Today is February 1, {expected[:4]}. Please {verb} my {noun} on "
        f"{phrase} {when}. Use the appropriate tool once."
    )


@app.function
def outcomes(model, case, wording, order):
    expected = CASES[case][2]
    return [year + expected[4:] for year in YEARS[model, case, wording, order]]


@app.cell(hide_code=True)
def _():
    mo.md("""
    **HERMES LABS  /  RESEARCH PLAYGROUND**

    # Right tool, wrong year

    Both models picked the intended tool on every request. Would you let
    the booking go through? Check the date before deciding.

    Each column below shows a saved response to the same question. We changed
    the format example in both tools. No tool ran and no booking was made.
    """)


@app.cell(hide_code=True)
def _():
    case = mo.ui.dropdown(list(CASES), value="Pickup", label="Task")
    model = mo.ui.dropdown(
        ["qwen3.5:0.8b", "qwen2.5:1.5b"], value="qwen3.5:0.8b", label="Model"
    )
    wording = mo.ui.dropdown(
        ["relative", "explicit"], value="relative", label="Year in request"
    )
    order = mo.ui.dropdown(["first", "last"], value="first", label="Requested tool")
    mo.hstack([case, model, wording, order], justify="start", wrap=True)
    return case, model, order, wording


@app.cell(hide_code=True)
def _(case, model, order, wording):
    _target, _, _expected = CASES[case.value]
    _dates = outcomes(model.value, case.value, wording.value, order.value)
    _counts = [
        sum(
            outcomes(model.value, _case, wording.value, _position)[_index]
            == CASES[_case][2]
            for _case in CASES
            for _position in ("first", "last")
        )
        for _index in range(3)
    ]
    _status = ["Correct" if _d == _expected else "**Wrong year**" for _d in _dates]
    mo.md(f"""
    > {question(case.value, wording.value)}

    All three calls chose `{_target}`. The requested date is **{_expected}**.

    | Date field | No example | 2022-01-01 | 2024-01-01 |
    | --- | --- | --- | --- |
    | Returned date | {_dates[0]} | {_dates[1]} | {_dates[2]} |
    | This call | {_status[0]} | {_status[1]} | {_status[2]} |
    | Correct across all four tasks and both orders | {_counts[0]}/8 | {_counts[1]}/8 | {_counts[2]}/8 |

    The last row keeps the selected model and wording fixed. Each task appears twice.
    """)


@app.cell(hide_code=True)
def _():
    mo.md("""
    **Try to disprove a simple explanation.** Pick Visit, qwen3.5:0.8b and
    relative. Does the returned year always match the example? Switch to
    explicit, then change the model. Which changes matter here?

    Across all 96 saved calls, 96 chose the tool and 86 also supplied the right
    date. This small exercise measures four fictional tasks with repeated
    variants. A separate test would be needed for your own workflow.

    [See the calls and run the check locally](https://github.com/hermes-labs-ai/research-replay-labs/tree/main/examples/date-arguments)
    """)


if __name__ == "__main__":
    app.run()
