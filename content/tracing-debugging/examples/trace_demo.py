"""Replay three fictional evidence-to-answer paths with sanitized records."""

import json


FIXTURE = {"id": "paper-001", "title": "Virtual paper", "status": "available"}
EXPECTED = "available"
FIELDS = {
    "retrieve": ("resource_id", "matches", "has_status"),
    "context": ("has_status",),
    "answer": ("outcome",),
}


def add_span(trace, name, duration_ms, attrs):
    span_id = f"s{len(trace) + 1}"
    trace.append({
        "trace_id": "t-104",
        "span_id": span_id,
        "parent_span_id": None if name == "review_status" else "s1",
        "name": name,
        "duration_ms": duration_ms,
        "attributes": {key: attrs[key] for key in FIELDS.get(name, ())},
    })


def replay(fixture, context_fields, recorded_answer):
    trace = []
    add_span(trace, "review_status", 12, {})
    add_span(trace, "retrieve", 3, {
        "resource_id": "paper-001",
        "matches": int(fixture is not None),
        "has_status": bool(fixture and "status" in fixture),
        "internal_note": "LOCAL-PRIVATE-NOTE",
    })
    context = {key: fixture[key] for key in context_fields if fixture and key in fixture}
    add_span(trace, "context", 1, {"has_status": "status" in context})
    add_span(trace, "answer", 8, {
        "outcome": "correct" if recorded_answer == EXPECTED else "wrong",
        "raw_response": recorded_answer,
    })
    return trace


def first_divergence(trace):
    _, retrieve, context, answer = trace
    if not retrieve["attributes"]["has_status"]:
        return "retrieve"
    if not context["attributes"]["has_status"]:
        return "context"
    if answer["attributes"]["outcome"] == "wrong":
        return "answer"
    return "none"


if __name__ == "__main__":
    cases = [
        ("healthy", FIXTURE, ("title", "status"), EXPECTED, "none"),
        ("missing_record", None, ("title", "status"), "unknown", "retrieve"),
        ("dropped_field", FIXTURE, ("title",), "unknown", "context"),
        ("wrong_answer", FIXTURE, ("title", "status"), "archived", "answer"),
    ]
    for label, fixture, fields, recorded_answer, expected_stage in cases:
        trace = replay(fixture, fields, recorded_answer)
        stage = first_divergence(trace)
        assert stage == expected_stage
        print(f"{label}: first_divergence={stage}")
        if label == "dropped_field":
            print(json.dumps(trace[2], sort_keys=True))
        assert "LOCAL-PRIVATE-NOTE" not in json.dumps(trace)
        assert "raw_response" not in json.dumps(trace)
