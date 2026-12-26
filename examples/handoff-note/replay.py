"""Replay one handoff with two notes. Run: python3 replay.py

A fixed rule stands in for the next agent. Nothing here calls a model.
"""

TASK = ["Fix the start time", "Test the sign-up link"]

NOTE_1 = {"status": "Done"}

NOTE_2 = {
    "status": "Not finished",
    "evidence": {"Fix the start time": "page now reads 7:00 PM"},
    "unchecked": ["Test the sign-up link"],
}


def decide(note, item):
    """Choose an action for one item using only what the note says."""
    if item in note.get("unchecked", []):
        return "CHECK", "note says unchecked"
    if item in note.get("evidence", {}):
        return "SKIP", note["evidence"][item]
    if note.get("status") == "Done":
        return "SKIP", 'note says "Done"'
    return "CHECK", "note doesn't cover it"


def replay(title, note):
    print(f"\n{title}")
    print(f"  status: {note['status']}")
    for item, proof in note.get("evidence", {}).items():
        print(f"  evidence: {item} -> {proof}")
    for item in note.get("unchecked", []):
        print(f"  unchecked: {item}")

    print("Simulated next agent")
    open_checks = 0
    for item in TASK:
        action, reason = decide(note, item)
        open_checks += action == "CHECK"
        print(f"  {action:<5}  {item:<21}  ({reason})")
    print("  NEXT   " + ("Finish the check, then announce" if open_checks
                         else "Announce the event"))


print("Task: get an event page ready to announce.")
print("The start time is fixed and checked. The sign-up link is untested.")
print("The next agent gets the two-item task list and the note, nothing else.")

replay("NOTE 1", NOTE_1)
replay("NOTE 2", NOTE_2)

print("""
The work was the same both times. Only the note changed.
A fixed rule made these choices and no AI model ran, so a real agent may
act differently.""")
