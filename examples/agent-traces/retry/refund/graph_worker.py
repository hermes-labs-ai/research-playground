"""Native LangGraph checkpoints. A fresh process reopens the same thread."""
import json
from pathlib import Path
import sqlite3
import sys
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from worker import propose, settle


class State(TypedDict, total=False):
    snapshot: list[int]
    report: str


def run(database, mode):
    with sqlite3.connect(database) as db:
        def prepare(state):
            return {"snapshot": list(propose(db))}

        def refund(state):
            return {"report": settle(db, tuple(state["snapshot"]), mode)}

        flow = StateGraph(State)
        flow.add_node("prepare", prepare)
        flow.add_node("refund", refund)
        flow.add_edge(START, "prepare")
        flow.add_edge("prepare", "refund")
        flow.add_edge("refund", END)
        config = {"configurable": {"thread_id": "refund-local"}}
        checkpoint = Path(database).with_name("graph.sqlite")
        with SqliteSaver.from_conn_string(str(checkpoint)) as saver:
            graph = flow.compile(checkpointer=saver)
            state = graph.get_state(config)
            if state.created_at and not state.next:
                return state.values["report"]
            initial = None if state.next else {}
            result = graph.invoke(initial, config, durability="sync")
            return result["report"]


if __name__ == "__main__":
    print(json.dumps({"report": run(*sys.argv[1:])}), flush=True)
