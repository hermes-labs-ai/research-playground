"""Reproduce the approval boundary using an offline synthetic Temporal history."""
import asyncio
from datetime import timedelta
import json

from temporalio import workflow
from temporalio.api.enums.v1 import EventType
from temporalio.api.history.v1 import HistoryEvent
from temporalio.client import WorkflowHistory
from temporalio.worker import Replayer

from check import exercise, verify


@workflow.defn
class Refund:
    def __init__(self):
        self.approval = None

    @workflow.signal
    async def approve(self, snapshot: list[int]):
        self.approval = snapshot

    @workflow.run
    async def run(self, snapshot: list[int]) -> str:
        await workflow.wait_condition(lambda: self.approval is not None)
        if self.approval != snapshot:
            return "review"
        return await workflow.execute_activity(
            "refund", snapshot, start_to_close_timeout=timedelta(seconds=30),
            result_type=str,
        )


def history(approval, recorded_refund=None):
    """An authored history, with the signal between two workflow tasks."""
    events = []
    run_id = "00000000-0000-4000-8000-000000000001"

    def add(kind):
        event = HistoryEvent(event_id=len(events) + 1,
                             event_type=EventType.Value("EVENT_TYPE_" + kind.upper()))
        event.event_time.seconds = 1700000000 + event.event_id
        events.append(event)
        return getattr(event, kind + "_event_attributes")

    def payload(container, value):
        item = container.payloads.add()
        item.metadata["encoding"] = b"json/plain"
        item.data = json.dumps(value).encode()

    def task():
        add("workflow_task_scheduled").task_queue.name = "local"
        started = add("workflow_task_started")
        started.scheduled_event_id = len(events) - 1
        complete = add("workflow_task_completed")
        complete.scheduled_event_id = len(events) - 2
        complete.started_event_id = len(events) - 1

    start = add("workflow_execution_started")
    start.workflow_type.name = "Refund"
    start.task_queue.name = "local"
    start.original_execution_run_id = run_id
    start.first_execution_run_id = run_id
    start.workflow_task_timeout.seconds = 10
    start.attempt = 1
    payload(start.input, [1, 18000])
    task()
    signal = add("workflow_execution_signaled")
    signal.signal_name = "approve"
    payload(signal.input, approval)
    task()
    # Keep the recorded refund identical in both cases. A mismatched approval
    # should make this activity schedule incompatible with the workflow.
    activity = add("activity_task_scheduled")
    activity.activity_type.name = "refund"
    activity.activity_id = "1"
    activity.task_queue.name = "local"
    activity.workflow_task_completed_event_id = len(events) - 1
    activity.start_to_close_timeout.seconds = 30
    payload(activity.input, recorded_refund or [1, 18000])
    started = add("activity_task_started")
    started.scheduled_event_id = len(events) - 1
    done = add("activity_task_completed")
    done.scheduled_event_id = len(events) - 2
    done.started_event_id = len(events) - 1
    payload(done.result, "paid")
    task()
    completed = add("workflow_execution_completed")
    completed.workflow_task_completed_event_id = len(events) - 1
    payload(completed.result, "paid")
    return WorkflowHistory("refund-local", events)


async def main():
    replay = Replayer(workflows=[Refund])
    for case in ("approval-during-outage", "changed-amount"):
        # The isolated activity finishes first. Read the receiver independently,
        # then author a separate history using the observed amount as input.
        observation = exercise(case, "activity_worker.py")
        _, revision, cents = observation["ledger"][0]
        approval = observation["approval"]
        recorded = [revision, cents]
        await replay.replay_workflow(history(list(approval), recorded_refund=recorded))
        verify(case, observation)
        verdict = "accepted" if observation["effect_correct"] else "REJECTED"
        print(f"{case}: replay succeeded, activity reported {observation['report']}")
        print(f"  approved {list(approval)}, ledger before {observation['snapshots']['before']}")
        print(f"  ledger after {observation['ledger']}, payment {verdict}")

    result = await replay.replay_workflow(history([2, 12000]), raise_on_replay_failure=False)
    failure = type(result.replay_failure).__name__
    print("Changed approval with recorded refund:", failure)
    if failure != "NondeterminismError":
        raise RuntimeError("Expected a deterministic replay mismatch")


if __name__ == "__main__":
    asyncio.run(main())
