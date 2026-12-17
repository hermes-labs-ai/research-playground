"""Read one sanitised fixture from stdin. No model, database or runtime needed."""

import argparse
import json
import sys


def fields(attrs):
    result = {a["key"]: a["value"]["stringValue"] for a in attrs}
    if len(result) != len(attrs):
        raise ValueError("Repeated attribute")
    return result


def read(data, action="Q8", view="all"):
    """Join within one trace, tenant and tool. Never infer a writer from order."""
    traces = set()
    approvals, attempts, receipts, executions = {}, {}, {}, {}
    adapters = set()
    for group in data["resourceSpans"]:
        service = fields(group["resource"]["attributes"])["service.name"]
        for scope in group["scopeSpans"]:
            for span in scope["spans"]:
                traces.add(span["traceId"])
                attrs = fields(span["attributes"])
                name, sid = span["name"], span["spanId"]
                if (
                    service == "goose"
                    and name == "execute_tool"
                    and attrs.get("gen_ai.tool.name") == "ticket__create_ticket"
                ):
                    cid = attrs["gen_ai.tool.call.id"]
                    if cid in executions:
                        raise ValueError("Repeated tool identity")
                    executions[cid] = {"span": sid, "error": attrs.get("error.type")}
                if attrs.get("action.id") != action:
                    continue
                if (service, name) in {
                    ("inspect", "approval"),
                    ("inspect", "attempt"),
                    ("goose-cli-adapter", "attempt"),
                }:
                    adapters.add(service)
                    key = attrs["attempt.id"]
                    bucket, field = (
                        (approvals, "decision")
                        if name == "approval"
                        else (attempts, "reply")
                    )
                    if key in bucket:
                        raise ValueError("Repeated runtime identity")
                    bucket[key] = {"span": sid, field: attrs[field]}
                    if service == "goose-cli-adapter":
                        bucket[key]["call"] = attrs["gen_ai.tool.call.id"]
                if (
                    service == "sqlite-service"
                    and name == "create.receipt"
                    and view != "calls"
                ):
                    creator = attrs.get("creator.attempt") if view == "all" else None
                    receipts.setdefault(attrs["ticket.id"], {}).setdefault(
                        creator, set()
                    ).add(sid)
    if len(traces) != 1 or len(adapters) > 1:
        raise ValueError("Expected one runtime and one trace")
    linked = set()
    for item in attempts.values():
        if "call" in item:
            cid = item["call"]
            if cid in linked:
                raise ValueError("Multiple attempts for one tool call")
            linked.add(cid)
            item["execution"] = executions.get(cid)
    tickets = {}
    for ticket, claims in receipts.items():
        creators = set(claims) - {None}
        if len(creators) > 1:
            raise ValueError("Conflicting creators")
        creator = next(iter(creators), None)
        tickets[ticket] = {
            "receipts": sorted(set.union(*claims.values())),
            "creator": creator if creator in attempts else "unknown",
            "creator_evidence": sorted(claims[creator]) if creator in attempts else [],
        }
    return {
        "action": action,
        "approvals": approvals,
        "attempts": attempts,
        "creation": "confirmed" if tickets else "unconfirmed",
        "tickets": tickets,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view", choices=["calls", "effect", "all"], default="all")
    print(
        json.dumps(
            read(json.load(sys.stdin), view=parser.parse_args().view),
            sort_keys=True,
            indent=2,
        )
    )
