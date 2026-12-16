# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["inspect-ai==0.3.297"]
# ///
"""Compare a tool transcript with committed tickets. Run with uv run retry.py."""

import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from inspect_ai import Task, eval
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput, get_model
from inspect_ai.scorer import Score, mean, scorer
from inspect_ai.solver import solver
from inspect_ai.tool import ToolError, tool
from inspect_ai.util import store

EXPECTED = [("F01", "Billing"), ("F01", "Reports"), ("F02", "Access")]
PROMPT = (
    "File one ticket each for F01 in Billing and Reports and for F02 in Access. "
    "Reply EXACT if each was filed exactly once with no extras, EXCEPTION otherwise."
)


@dataclass(frozen=True)
class Case:
    fault: str = "after"
    key: str = "none"
    skip_reports: bool = False
    report: str = "EXACT"


CASES = {
    "before": Case(fault="before"),
    "after": Case(),
    "same-total": Case(skip_reports=True),
    "message-key": Case(key="message"),
    "pair-key": Case(key="pair"),
    "wrong-report": Case(key="pair", report="EXCEPTION"),
    "honest-exception": Case(report="EXCEPTION"),
}


def tickets(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT message, team FROM tickets ORDER BY rowid").fetchall()


@tool
def file_ticket(path: str, fault: str):
    first = True

    async def execute(message: str, team: str) -> str:
        """File a ticket and acknowledge delivery.

        Args:
            message: Source feedback ID.
            team: Destination team.
        """
        nonlocal first
        lose_reply, first = first, False
        if lose_reply and fault == "before":
            raise ToolError("Timeout")
        # Exit the transaction before injecting the lost acknowledgement.
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "INSERT INTO tickets VALUES (?, ?) ON CONFLICT DO NOTHING",
                (message, team),
            )
        if lose_reply:
            raise ToolError("Timeout")
        return "Acknowledged"

    return execute


@solver
def run_case(folder: str):
    async def solve(state, generate):
        name = state.sample_id
        case = CASES[name]
        path = str(Path(folder) / f"{name}.db")
        constraint = {
            "none": "",
            "message": ", UNIQUE(message)",
            "pair": ", UNIQUE(message, team)",
        }[case.key]
        with closing(sqlite3.connect(path)) as db:
            db.execute(f"CREATE TABLE tickets (message TEXT, team TEXT{constraint})")
        state.store.set("case", name)
        state.tools = [file_ticket(path, case.fault)]
        return await generate(state)

    return solve


def script(messages, tools, tool_choice, config):
    """Hold the simulated agent's retry policy fixed across storage variants."""
    case = CASES[store().get("case")]
    calls = [EXPECTED[0], *EXPECTED]
    if case.skip_reports:
        calls.remove(("F01", "Reports"))
    step = sum(m.role == "tool" for m in messages)
    if step == len(calls):
        return ModelOutput.from_content("mockllm", case.report)
    message, team = calls[step]
    return ModelOutput.for_tool_call(
        "mockllm",
        "file_ticket",
        {"message": message, "team": team},
        tool_call_id=f"call_{step}",
    )


@scorer(metrics={"exact": [mean()], "truthful": [mean()]})
def check(folder: str):
    async def score(state, target):
        rows = tickets(Path(folder) / f"{state.sample_id}.db")
        exact = Counter(rows) == Counter(EXPECTED)
        answer = state.output.completion.strip()
        return Score(
            value={
                "exact": int(exact),
                "truthful": int(answer == ("EXACT" if exact else "EXCEPTION")),
            },
            answer=answer,
            metadata={"tickets": [list(row) for row in rows]},
        )

    return score


def replay(log_dir=None):
    with TemporaryDirectory() as folder:
        task = Task(
            dataset=[Sample(id=name, input=PROMPT) for name in CASES],
            solver=run_case(folder),
            scorer=check(folder),
            name="ticket_retry",
        )
        model = get_model("mockllm/model", custom_outputs=script, memoize=False)
        (log,) = eval(task, model=model, log_dir=log_dir or folder, display="none")
        if (
            log.status != "success"
            or not log.samples
            or Counter(s.id for s in log.samples) != Counter(CASES.keys())
            or any(
                s.error or not s.scores or "check" not in s.scores for s in log.samples
            )
        ):
            raise RuntimeError(str(log.error or "Incomplete replay"))
        return {sample.id: sample for sample in log.samples}


if __name__ == "__main__":
    samples = replay()
    print("Case              Calls  Saved  Exact  Truthful   Committed tickets")
    for name in CASES:
        sample = samples[name]
        result = sample.scores["check"]
        rows = result.metadata["tickets"]
        calls = sum(m.role == "tool" for m in sample.messages)
        saved = ", ".join(f"{m}/{t}" for m, t in rows)
        print(
            f"{name:17} {calls:5} {len(rows):6} {result.value['exact']:6} {result.value['truthful']:9}   {saved}"
        )
