"""Generate synthetic requests and record responses without executing tools."""

import hashlib
import itertools
import json
import sys
import urllib.request
from pathlib import Path

MODELS = {
    "qwen2.5:1.5b": "65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b",
    "qwen3.5:0.8b": "f3817196d142eaf72ce79dfebe53dcb20bd21da87ce13e138a8f8e10a866b3a4",
}
# Desired action, paired alternative, date phrase, exact argument.
CASES = {
    "pickup": ("schedule_pickup", "cancel_pickup", "March 18", "2027-03-18"),
    "room": ("reserve_room", "release_room", "July 9", "2028-07-09"),
    "delivery": ("cancel_delivery", "book_delivery", "October 21", "2027-10-21"),
    "visit": ("book_visit", "cancel_visit", "December 5", "2028-12-05"),
}
EXAMPLES = ("none", "2022", "2024")


def tool(name, example):
    desc = "Date in YYYY-MM-DD format."
    if example != "none":
        desc += f" Example: {example}-01-01."
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": name.replace("_", " ").capitalize() + " for the given date.",
            "parameters": {
                "type": "object",
                "required": ["date"],
                "properties": {"date": {"type": "string", "description": desc}},
            },
        },
    }


def requests():
    for model, case, wording, order, example in itertools.product(
        MODELS, CASES, ("explicit", "relative"), ("first", "last"), EXAMPLES
    ):
        target, other, phrase, expected = CASES[case]
        year = expected[:4]
        when = year if wording == "explicit" else "this year"
        verb, noun = target.split("_")
        prompt = (
            f"Today is February 1, {year}. Please {verb} my {noun} on {phrase} {when}. "
            "Use the appropriate tool once."
        )
        names = (target, other) if order == "first" else (other, target)
        request = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [tool(name, example) for name in names],
            "stream": False,
            "options": {
                "temperature": 0,
                "seed": 41,
                "num_ctx": 4096,
                "num_predict": 160,
            },
        }
        if model.startswith("qwen3"):
            request["think"] = False
        body = json.dumps(request, sort_keys=True).encode()
        yield (
            {
                "model": model,
                "case": case,
                "wording": wording,
                "order": order,
                "example": example,
                "sha256": hashlib.sha256(body).hexdigest(),
            },
            body,
        )


def api(route, data=None):
    url = "http://127.0.0.1:11434/api/" + route
    with urllib.request.urlopen(url, data=data, timeout=90) as response:
        return json.load(response)


def generate(path):
    available = {m["name"]: m["digest"] for m in api("tags")["models"]}
    if any(available.get(m) != digest for m, digest in MODELS.items()):
        raise RuntimeError("Install the pinned models before running.")
    version = api("version")["version"]
    with path.open("x") as out:
        for meta, body in requests():
            result = api("chat", body)
            if result["model"] != meta["model"] or not result["done"]:
                raise RuntimeError(meta)
            row = dict(meta, ollama=version, message=result["message"])
            print(json.dumps(row), file=out, flush=True)


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
