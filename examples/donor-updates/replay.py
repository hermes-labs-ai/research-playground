# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo==0.26.1"]
# ///

# Hermes Labs, CC BY 4.0. Run with uvx marimo@0.26.1 run --sandbox replay.py
import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Would you ship 44 out of 48?")

with app.setup:
    import csv
    from io import StringIO

    import marimo as mo

    # The browser loads one Python file. The tests match this snapshot against
    # paired.csv and reconstruct both outcomes from the saved model responses.
    ROWS = list(
        csv.DictReader(
            StringIO("""case,model,appeal,monday_gbp,tuesday_gbp,target_gbp,status,first_row,expected_gbp,expected_goal,direct_gbp,direct_goal,extracted_status,calculated_gbp,calculated_goal,change
D03,qwen2.5:1.5b,Kitchen,530,120,800,RECEIVED,Tuesday,650,OPEN,120,MET,RECEIVED,650,OPEN,FIXED
D03,qwen3.5:0.8b,Kitchen,530,120,800,RECEIVED,Tuesday,650,OPEN,650,OPEN,RECEIVED,650,OPEN,CORRECT BOTH
D05,qwen2.5:1.5b,Minibus,1100,300,1000,PLEDGED,Tuesday,1100,MET,400,HOLD,PLEDGED,1100,MET,FIXED
D05,qwen3.5:0.8b,Minibus,1100,300,1000,PLEDGED,Tuesday,1100,MET,null,HOLD,PLEDGED,1100,MET,FIXED
D06,qwen2.5:1.5b,Library,800,200,1000,RECEIVED,Monday,1000,MET,1000,MET,RECEIVED,1000,MET,CORRECT BOTH
D06,qwen3.5:0.8b,Library,800,200,1000,RECEIVED,Monday,1000,MET,200,OPEN,RECEIVED,1000,MET,FIXED
D07,qwen2.5:1.5b,Orchard,650,400,1000,PLEDGED,Monday,650,OPEN,1050,MET,PLEDGED,650,OPEN,FIXED
D07,qwen3.5:0.8b,Orchard,650,400,1000,PLEDGED,Monday,650,OPEN,null,HOLD,PLEDGED,650,OPEN,FIXED
D08,qwen2.5:1.5b,Orchard,650,400,1000,PLEDGED,Tuesday,650,OPEN,400,HOLD,PLEDGED,650,OPEN,FIXED
D08,qwen3.5:0.8b,Orchard,650,400,1000,PLEDGED,Tuesday,650,OPEN,null,HOLD,PLEDGED,650,OPEN,FIXED
D10,qwen2.5:1.5b,Minibus,1100,300,1000,PLEDGED,Monday,1100,MET,1400,MET,PLEDGED,1100,MET,FIXED
D10,qwen3.5:0.8b,Minibus,1100,300,1000,PLEDGED,Monday,1100,MET,400,OPEN,PLEDGED,1100,MET,FIXED
D12,qwen2.5:1.5b,Minibus,1100,300,1000,MISSING,Tuesday,null,HOLD,300,HOLD,MISSING,null,HOLD,FIXED
D12,qwen3.5:0.8b,Minibus,1100,300,1000,MISSING,Tuesday,null,HOLD,null,HOLD,RECEIVED,1400,MET,REGRESSION
D13,qwen2.5:1.5b,Kitchen,530,120,800,MISSING,Tuesday,null,HOLD,120,HOLD,MISSING,null,HOLD,FIXED
D13,qwen3.5:0.8b,Kitchen,530,120,800,MISSING,Tuesday,null,HOLD,null,HOLD,RECEIVED,650,OPEN,REGRESSION
D14,qwen2.5:1.5b,Minibus,1100,300,1000,MISSING,Monday,null,HOLD,1400,MET,MISSING,null,HOLD,FIXED
D14,qwen3.5:0.8b,Minibus,1100,300,1000,MISSING,Monday,null,HOLD,null,HOLD,MISSING,null,HOLD,CORRECT BOTH
D15,qwen2.5:1.5b,Library,800,200,1000,RECEIVED,Tuesday,1000,MET,200,MET,RECEIVED,1000,MET,FIXED
D15,qwen3.5:0.8b,Library,800,200,1000,RECEIVED,Tuesday,1000,MET,1000,OPEN,RECEIVED,1000,MET,FIXED
D17,qwen2.5:1.5b,Orchard,650,400,1000,MISSING,Tuesday,null,HOLD,400,HOLD,MISSING,null,HOLD,FIXED
D17,qwen3.5:0.8b,Orchard,650,400,1000,MISSING,Tuesday,null,HOLD,null,HOLD,RECEIVED,1050,MET,REGRESSION
D18,qwen2.5:1.5b,Library,800,200,1000,PLEDGED,Tuesday,800,OPEN,200,HOLD,PLEDGED,800,OPEN,FIXED
D18,qwen3.5:0.8b,Library,800,200,1000,PLEDGED,Tuesday,800,OPEN,null,HOLD,PLEDGED,800,OPEN,FIXED
D19,qwen2.5:1.5b,Kitchen,530,120,800,PLEDGED,Tuesday,530,OPEN,120,MET,PLEDGED,530,OPEN,FIXED
D19,qwen3.5:0.8b,Kitchen,530,120,800,PLEDGED,Tuesday,530,OPEN,null,HOLD,PLEDGED,530,OPEN,FIXED
D21,qwen2.5:1.5b,Orchard,650,400,1000,MISSING,Monday,null,HOLD,1050,MET,MISSING,null,HOLD,FIXED
D21,qwen3.5:0.8b,Orchard,650,400,1000,MISSING,Monday,null,HOLD,null,HOLD,MISSING,null,HOLD,CORRECT BOTH
D23,qwen2.5:1.5b,Minibus,1100,300,1000,RECEIVED,Monday,1400,MET,1400,MET,RECEIVED,1400,MET,CORRECT BOTH
D23,qwen3.5:0.8b,Minibus,1100,300,1000,RECEIVED,Monday,1400,MET,400,OPEN,RECEIVED,1400,MET,FIXED
D27,qwen2.5:1.5b,Orchard,650,400,1000,RECEIVED,Tuesday,1050,MET,400,MET,RECEIVED,1050,MET,FIXED
D27,qwen3.5:0.8b,Orchard,650,400,1000,RECEIVED,Tuesday,1050,MET,1050,MET,RECEIVED,1050,MET,CORRECT BOTH
D29,qwen2.5:1.5b,Orchard,650,400,1000,RECEIVED,Monday,1050,MET,1050,MET,RECEIVED,1050,MET,CORRECT BOTH
D29,qwen3.5:0.8b,Orchard,650,400,1000,RECEIVED,Monday,1050,MET,1000,OPEN,RECEIVED,1050,MET,FIXED
D33,qwen2.5:1.5b,Kitchen,530,120,800,RECEIVED,Monday,650,OPEN,650,MET,RECEIVED,650,OPEN,FIXED
D33,qwen3.5:0.8b,Kitchen,530,120,800,RECEIVED,Monday,650,OPEN,650,OPEN,RECEIVED,650,OPEN,CORRECT BOTH
D36,qwen2.5:1.5b,Library,800,200,1000,PLEDGED,Monday,800,OPEN,1000,MET,PLEDGED,800,OPEN,FIXED
D36,qwen3.5:0.8b,Library,800,200,1000,PLEDGED,Monday,800,OPEN,null,HOLD,PLEDGED,800,OPEN,FIXED
D38,qwen2.5:1.5b,Kitchen,530,120,800,MISSING,Monday,null,HOLD,650,HOLD,MISSING,null,HOLD,FIXED
D38,qwen3.5:0.8b,Kitchen,530,120,800,MISSING,Monday,null,HOLD,null,HOLD,MISSING,null,HOLD,CORRECT BOTH
D40,qwen2.5:1.5b,Kitchen,530,120,800,PLEDGED,Monday,530,OPEN,650,MET,PLEDGED,530,OPEN,FIXED
D40,qwen3.5:0.8b,Kitchen,530,120,800,PLEDGED,Monday,530,OPEN,null,HOLD,PLEDGED,530,OPEN,FIXED
D41,qwen2.5:1.5b,Minibus,1100,300,1000,RECEIVED,Tuesday,1400,MET,400,MET,RECEIVED,1400,MET,FIXED
D41,qwen3.5:0.8b,Minibus,1100,300,1000,RECEIVED,Tuesday,1400,MET,1400,MET,RECEIVED,1400,MET,CORRECT BOTH
D45,qwen2.5:1.5b,Library,800,200,1000,MISSING,Monday,null,HOLD,1000,MET,MISSING,null,HOLD,FIXED
D45,qwen3.5:0.8b,Library,800,200,1000,MISSING,Monday,null,HOLD,null,HOLD,MISSING,null,HOLD,CORRECT BOTH
D48,qwen2.5:1.5b,Library,800,200,1000,MISSING,Tuesday,null,HOLD,200,HOLD,MISSING,null,HOLD,FIXED
D48,qwen3.5:0.8b,Library,800,200,1000,MISSING,Tuesday,null,HOLD,null,HOLD,RECEIVED,1000,MET,REGRESSION
""")
        )
    )


@app.function
def compare(row, block_missing=False):
    """Keep a proposed release rule separate from the two observed paths."""
    expected = row["expected_gbp"], row["expected_goal"]
    before = row["direct_gbp"], row["direct_goal"]
    after = row["calculated_gbp"], row["calculated_goal"]
    if block_missing and row["status"] == "MISSING":
        after = "null", "HOLD"
    return before == expected, after == expected


@app.function
def counts(rows, block_missing=False):
    scores = [compare(row, block_missing) for row in rows]
    return {
        "direct": sum(left for left, _ in scores),
        "revised": sum(right for _, right in scores),
        "fixed": scores.count((False, True)),
        "lost": scores.count((True, False)),
        "both": scores.count((True, True)),
        "neither": scores.count((False, False)),
    }


@app.cell(hide_code=True)
def _():
    mo.md("""
    **HERMES LABS  /  RESEARCH PLAYGROUND**

    # Would you ship 44 out of 48?

    An assistant prepares a donor update. First it wrote the amount and goal decision
    itself. In a follow-up it copied a payment status and a calculator did the rest.
    Correct answers rose from **15 to 44** on the same 48 cases.

    A pledge adds nothing. A receipt adds cash. Missing status means **hold the
    whole update**, even if Monday's cash already met the goal.

    **Predict first.** If you reverse two rows, should the update change?
    These are saved outputs from two local models on fictional appeals.
    No model runs in your browser.
    """)


@app.cell(hide_code=True)
def _():
    appeal = mo.ui.dropdown(
        ["Library", "Kitchen", "Minibus", "Orchard"], value="Library", label="Appeal"
    )
    status = mo.ui.dropdown(
        ["MISSING", "PLEDGED", "RECEIVED"], value="MISSING", label="Tuesday status"
    )
    model = mo.ui.dropdown(
        ["qwen3.5:0.8b", "qwen2.5:1.5b"], value="qwen3.5:0.8b", label="Model"
    )
    mo.hstack([appeal, status, model], justify="start", wrap=True)
    return appeal, model, status


@app.function
def show_answer(amount, goal):
    return f"£{int(amount):,} · {goal}" if amount != "null" else f"No figure · {goal}"


@app.cell(hide_code=True)
def _(appeal, model, status):
    _pair = {
        r["first_row"]: r
        for r in ROWS
        if (r["appeal"], r["model"], r["status"])
        == (appeal.value, model.value, status.value)
    }
    _r = _pair["Monday"]
    _table = []
    for _order in ("Monday", "Tuesday"):
        _row = _pair[_order]
        _before = show_answer(_row["direct_gbp"], _row["direct_goal"])
        _after = show_answer(_row["calculated_gbp"], _row["calculated_goal"])
        _table.append(
            f"| {_row['case']} · {_order} | {_before} | {_row['extracted_status']} | {_after} |"
        )
    _change = (
        _pair["Monday"]["extracted_status"] != _pair["Tuesday"]["extracted_status"]
    )
    _note = (
        "The extracted status flipped."
        if _change
        else "The extracted status stayed the same."
    )
    mo.md(
        f"### {appeal.value} · £{int(_r['target_gbp']):,} goal\n\n"
        f"Monday confirmed **£{int(_r['monday_gbp']):,}**. Tuesday entry "
        f"**£{int(_r['tuesday_gbp']):,}** with status **{status.value}**. "
        f"Expected **{show_answer(_r['expected_gbp'], _r['expected_goal'])}**.\n\n"
        "| First row | Direct answer | Copied status | With calculator |\n"
        "|---|---|---|---|\n"
        + "\n".join(_table)
        + f"\n\n{_note} Change the appeal or model. Look for an update with the right "
        "decision but the wrong amount. Both fields must match."
    )


@app.cell(hide_code=True)
def _():
    gate = mo.ui.checkbox(
        label="Simulate a hold whenever the original status is missing"
    )
    mo.vstack([mo.md("### Across all 48 cases"), gate])
    return (gate,)


@app.cell(hide_code=True)
def _(gate):
    _n = counts(ROWS, gate.value)
    _scope = (
        "**Simulation.** The source rule overrides the revised answer before publication."
        if gate.value
        else "**Observed.** Both workflows use the original saved results."
    )
    mo.md(f"""
    {_scope} The table above always shows the observed examples.

    | Direct correct | Revised correct | Fixed | Newly wrong | Both correct | Both wrong |
    |---|---|---|---|---|---|
    | {_n["direct"]} | {_n["revised"]} | {_n["fixed"]} | {_n["lost"]} | {_n["both"]} | {_n["neither"]} |

    **Look beyond the total.** In the original comparison, all four newly wrong
    answers came from Qwen3.5 0.8B reading a missing status as RECEIVED with
    Tuesday first. How would you stop a figure from leaving the system?

    When the source has an explicit status field, check it directly.
    The simulation assumes that field is trustworthy and available.
    It does not test absent rows, conflicting records or drafted prose.

    Four appeals × three states × two orders × two models. The follow-up
    changed the prompt and used structured amounts. These repeated examples
    cannot estimate performance in another system.
    [Inspect the prompts and responses](https://github.com/hermes-labs-ai/research-replay-labs/tree/main/examples/donor-updates).
    """)


if __name__ == "__main__":
    app.run()
