"""Create two isolated Inspect trials and project observed events to synthetic OTLP."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from inspect_ai import Task, eval
from inspect_ai.approval import ApprovalPolicy, auto_approver
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput, get_model
from inspect_ai.solver import generate, use_tools
from inspect_ai.tool import ToolError, tool


@tool
def create_ticket(path: str, before: bool):
    async def execute(action: str, attempt: str) -> str:
        """Create one ticket per action and acknowledge delivery.

        Args:
            action: Stable request identifier.
            attempt: Distinct attempt identifier.
        """
        if before and attempt == "A1":
            raise ToolError("Timeout")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "INSERT INTO tickets VALUES (?, ?, ?) ON CONFLICT(action) DO NOTHING",
                (action, "T52", attempt),
            )
        if attempt == "A1":
            raise ToolError("Timeout")
        return "Acknowledged"

    return execute


def script(messages, tools, tool_choice, config):
    n = sum(m.role == "tool" for m in messages)
    if n == 2:
        return ModelOutput.from_content("mockllm", "Done")
    attempt = f"A{n + 1}"
    return ModelOutput.for_tool_call(
        "mockllm",
        "create_ticket",
        {"action": "Q8", "attempt": attempt},
        tool_call_id=attempt,
    )


def run(before):
    with TemporaryDirectory() as root:
        path = str(Path(root) / "service.db")
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE tickets(action TEXT PRIMARY KEY, ticket TEXT, creator TEXT)"
            )
        task = Task(
            dataset=[
                Sample(input="Open one support ticket for Q8. Retry a timeout once.")
            ],
            solver=[use_tools(create_ticket(path, before)), generate()],
            approval=[ApprovalPolicy(auto_approver(), tools="create_ticket")],
            name="ticket",
        )
        model = get_model("mockllm/model", custom_outputs=script, memoize=False)
        (log,) = eval(task, model=model, display="none", log_dir=root)
        if log.status != "success" or not log.samples or log.samples[0].error:
            raise RuntimeError(str(log.error or "Incomplete run"))
        observed = []
        for event in log.samples[0].events:
            if event.event == "approval":
                name, key, args, call_id, value = (
                    "approval",
                    "decision",
                    event.call.arguments,
                    event.call.id,
                    event.decision,
                )
            elif event.event == "tool":
                name, key, args, call_id, value = (
                    "attempt",
                    "reply",
                    event.arguments,
                    event.id,
                    event.error.message if event.error else event.result,
                )
            else:
                continue
            if args["attempt"] != call_id:
                raise ValueError("Call identity changed")
            observed.append(
                (name, {"action.id": args["action"], "attempt.id": call_id, key: value})
            )
        with closing(sqlite3.connect(path)) as db:
            ((action, ticket, creator),) = db.execute(
                "SELECT action,ticket,creator FROM tickets"
            ).fetchall()
        return observed, {
            "action.id": action,
            "ticket.id": ticket,
            "creator.attempt": creator,
        }
