# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo==0.26.1"]
# ///

# Hermes Labs, CC BY 4.0. Run with uvx marimo@0.26.1 run --sandbox receipt.py
import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Which receipt proves the move?")

with app.setup:
    import marimo as mo

    TARGET = {"request": "P4", "ticket": "T17", "queue": "A"}


@app.cell(hide_code=True)
def _():
    mo.md("""
    **HERMES LABS  /  RESEARCH PLAYGROUND**

    # Which receipt proves the move?

    Your support lead asks whether request **P4** moved ticket **T17** to
    queue **A**. A reviewer approved it and the agent submitted it for a
    final check. Someone finds a record saying the ticket moved.

    **Predict first.** Is the record for the right attempt? Change a single
    field to find out. Each setting represents a separate fictional export.
    """)
    return


@app.cell(hide_code=True)
def _():
    source = mo.ui.dropdown(
        ["Queue service", "Agent", "No record"], value="Queue service", label="Reported by"
    )
    request = mo.ui.dropdown(["P3", "P4"], value="P3", label="Request")
    ticket = mo.ui.dropdown(["T17", "T18"], value="T17", label="Ticket")
    queue = mo.ui.dropdown(["A", "B"], value="A", label="Queue")
    gate = mo.ui.checkbox(value=True, label="Include the final check that says P4 passed")
    mo.vstack([
        mo.md("### Edit the completion record"),
        mo.hstack([source, request, ticket, queue], justify="start", wrap=True),
        gate,
    ])
    return gate, queue, request, source, ticket


@app.function
def read_export(passed_record, reporter, attempt, item, destination):
    """Score only the two claims supported by this exercise's evidence rules."""
    decision = "Yes" if passed_record else "Unknown"
    if reporter == "No record":
        return decision, "Unknown", "No completion record appears in this export."
    fields = dict(request=attempt, ticket=item, queue=destination)
    missing = []
    if reporter != "Queue service":
        missing.append("The agent reported the move. Only the queue service can confirm it.")
    for name, expected in TARGET.items():
        if fields[name] != expected:
            missing.append(f"The {name} is {fields[name]}. We need {expected}.")
    if missing:
        return decision, "Unknown", " ".join(missing)
    return decision, "Yes", "The queue service confirms the move for this request, ticket and queue."


@app.cell(hide_code=True)
def _(gate, queue, request, source, ticket):
    _decision, _effect, _reason = read_export(
        gate.value, source.value, request.value, ticket.value, queue.value
    )
    _record = (
        "No completion record. The other three fields have no effect."
        if source.value == "No record"
        else f"{source.value} · move_completed · {request.value} · {ticket.value} → {queue.value}"
    )
    _gate_note = (
        "The final check records a pass for P4."
        if gate.value
        else "The export omits the final decision. A receipt cannot tell us what the check recorded."
    )
    mo.vstack([
        mo.callout(mo.md(f"**{_record}**"), kind="neutral"),
        mo.md(f"""
        | What can you tell the support lead? | Answer |
        | --- | --- |
        | Did P4 pass the final check? | **{_decision}** |
        | Did P4 move T17 to A? | **{_effect}** |
        """),
        mo.callout(
            mo.md(_reason + "\n\n" + _gate_note),
            kind="success" if _effect == "Yes" else "info",
        ),
    ])
    return


@app.cell(hide_code=True)
def _():
    mo.md("""
    ## Try to separate the answers

    1. Get **Yes** for the check and **Unknown** for the move.
    2. Reverse those answers. Which two records did you change?
    3. Can any setting prove that the move failed?

    Assume the records are accurate but the export may be incomplete.
    Only an explicit final decision establishes what the check recorded.
    Only a queue service completion record matching all three identifiers
    confirms this move. A missing or unrelated record leaves it unknown.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.accordion({
        "Check your reasoning": mo.md("""
        Start with P3 and the check visible. Switch to P4, keep T17 and A,
        then hide the check. The queue service confirms the move even though
        the recorded decision is now unknown.

        None of the choices includes an explicit failure. A receipt for P3
        tells us about another attempt. A matching P4 receipt proves a past
        move. To learn where T17 is now, ask for its current state.
        """)
    })
    return


@app.cell(hide_code=True)
def _():
    mo.md("""
    [Run the 15-minute group exercise](https://github.com/hermes-labs-ai/research-replay-labs/tree/main/examples/agent-traces)
    · [Compare two readers on nine exports](https://gist.github.com/roli-lpci/8f01c81aa89cb20cf28a305171af7ff6)

    Hermes Labs created this fictional exercise with AI assistance.
    [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
    """)
    return


if __name__ == "__main__":
    app.run()
