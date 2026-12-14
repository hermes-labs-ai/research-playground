"""Offline authorship replay. Python 3.10+. Hermes Labs, CC BY 4.0.

Only pass canonical server snapshots and internal policy findings. Never
deserialize these records from a report. A report only requests inspection.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    key: str
    text: str
    source: str
    author: str | None = None


@dataclass(frozen=True)
class Snapshot:
    item: str
    revision: str  # immutable, covering provenance and localized text
    owner: str
    fields: tuple[Field, ...]


@dataclass(frozen=True)
class Finding:
    item: str
    revision: str
    key: str
    text: str
    rule: str = "authored-text"


def identifier(value):
    return type(value) is str and bool(value) and value == value.strip()


def assess(snapshot, finding, target):
    """One finding, one target. Eligibility is only an authorship prerequisite."""
    if not isinstance(snapshot, Snapshot) or not isinstance(finding, Finding):
        return "review"
    if not all(map(identifier, (target, snapshot.item, snapshot.revision, finding.key))):
        return "review"
    if (finding.rule != "authored-text" or finding.item != snapshot.item
            or finding.revision != snapshot.revision or type(finding.text) is not str or not finding.text.strip()):
        return "review"
    if type(snapshot.fields) is not tuple:
        return "review"
    index = {}
    for field in snapshot.fields:
        if not isinstance(field, Field) or not identifier(field.key) or field.key in index:
            return "review"
        index[field.key] = field
    field = index.get(finding.key)
    if field is None or field.text != finding.text:
        return "review"
    if field.source == "catalog" and field.author is None:
        return "exclude"
    if field.source != "user" or not identifier(field.author):
        return "review"
    return "eligible" if field.author == target else "exclude"


def replay(snapshot, target, reports=1, guard=assess):
    """Toy report queue and hypothetical penalty sink. No accounts or network."""
    if type(reports) is not int or reports < 0:
        raise ValueError("expected nonnegative report count")
    if not reports:
        return (), ()
    decisions, writes = [], []
    for field in snapshot.fields:
        if "[flag]" in field.text:  # deterministic stand-in for a policy decision
            hit = Finding(snapshot.item, snapshot.revision, field.key, field.text)
            result = guard(snapshot, hit, target)
            decisions.append((field.key, result))
            if result == "eligible":
                writes.append((target, field.key))
    return tuple(decisions), tuple(writes)


def owner_only(snapshot, finding, target):
    return "eligible" if snapshot.owner == target else "exclude"


def demonstrate():
    title = Field("title", "[flag]", "catalog")
    caption = Field("caption", "[flag]", "user", "Ada")
    cases = [
        ("automatic title", (title,), ()),
        ("typed text", (caption,), (("Ada", "caption"),)),
        ("mixed, clean caption", (title, Field("caption", "hi", "user", "Ada")), ()),
        ("both flagged", (title, caption), (("Ada", "caption"),)),
        ("quoted sender", (Field("quote", "[flag]", "user", "Bo"),), ()),
        ("missing source", (Field("body", "[flag]", "unknown"),), ()),
    ]
    failures = []
    for name, fields, expected in cases:
        post = Snapshot(name, "v1", "Ada", fields)
        _, unsafe = replay(post, "Ada", guard=owner_only)
        decisions, guarded = replay(post, "Ada")
        print(f"{name:22} owner writes={len(unsafe)}  guarded={len(guarded)}  {decisions}")
        if not unsafe or guarded != expected or len(decisions) != len(unsafe):
            failures.append(name)
    if failures:
        raise RuntimeError(failures)


if __name__ == "__main__":
    demonstrate()
