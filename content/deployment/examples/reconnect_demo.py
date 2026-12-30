"""Exercise application replay decisions without opening a network connection."""

from dataclasses import dataclass
import json


@dataclass(frozen=True)
class Event:
    sequence: int
    status: str

    def as_sse(self):
        payload = json.dumps({"status": self.status})
        return f"id: {self.sequence}\nevent: task_status\ndata: {payload}\n\n"


def replay(session_tenant, task_tenant, cursor, retained, current):
    if session_tenant != task_tenant:
        return "DENIED", ()
    earliest_cursor = retained[0].sequence - 1 if retained else current.sequence
    if not earliest_cursor <= cursor <= current.sequence:
        return "SNAPSHOT", (current,)
    return "REPLAY", tuple(event for event in retained if event.sequence > cursor)


if __name__ == "__main__":
    history = (Event(1, "queued"), Event(2, "running"), Event(3, "completed"))
    resume, backlog = replay("north", "north", 1, history, history[-1])
    assert resume == "REPLAY" and [event.sequence for event in backlog] == [2, 3]
    print(f"resume from 1: {[event.sequence for event in backlog]}")
    print(backlog[-1].as_sse(), end="")

    seen = {1}
    applied = []
    for event in (*backlog, backlog[-1]):
        if event.sequence not in seen:
            applied.append(event.sequence)
            seen.add(event.sequence)
    assert applied == [2, 3]
    print(f"unique events applied: {applied}")

    recovery = replay("north", "north", 1, history[-1:], history[-1])
    assert recovery == ("SNAPSHOT", (history[-1],))
    print(f"expired cursor: {recovery[0]} at {recovery[1][0].sequence}")
    assert replay("south", "north", 1, history, history[-1]) == ("DENIED", ())
    print("other tenant: DENIED")
