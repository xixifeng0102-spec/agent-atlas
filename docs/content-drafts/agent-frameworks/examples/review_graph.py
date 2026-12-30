"""Run the real LangGraph runtime with a deterministic policy and local fixtures."""

from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class ReviewState(TypedDict, total=False):
    record_id: str
    action: Literal["read", "review", "blocked"]
    excerpt: str
    status: str
    approved: bool


RECORDS = {"paper-001": "工具选择实验，已整理"}


def choose(state: ReviewState) -> dict:
    if "excerpt" in state:
        return {"action": "review"}
    if state["record_id"] in RECORDS:
        return {"action": "read"}
    return {"action": "blocked"}


def read_record(state: ReviewState) -> dict:
    return {"excerpt": RECORDS[state["record_id"]]}


def review(state: ReviewState) -> dict:
    decision = interrupt(
        {"record_id": state["record_id"], "excerpt": state["excerpt"]}
    )
    approved = decision is True
    return {"approved": approved, "status": "approved" if approved else "rejected"}


def block(state: ReviewState) -> dict:
    return {"status": "not_found"}


def build_graph():
    graph = StateGraph(ReviewState)
    graph.add_node("choose", choose)
    graph.add_node("read", read_record)
    graph.add_node("review", review)
    graph.add_node("blocked", block)
    graph.add_edge(START, "choose")
    graph.add_conditional_edges(
        "choose",
        lambda state: state["action"],
        {"read": "read", "review": "review", "blocked": "blocked"},
    )
    graph.add_edge("read", "choose")
    graph.add_edge("review", END)
    graph.add_edge("blocked", END)
    return graph.compile(checkpointer=InMemorySaver())


def demo():
    graph = build_graph()
    for thread_id, answer, expected in (
        ("demo-approved", True, "approved"),
        ("demo-rejected", "true", "rejected"),
    ):
        config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
        events = list(
            graph.stream({"record_id": "paper-001"}, config, stream_mode="updates")
        )
        assert [next(iter(event)) for event in events] == [
            "choose", "read", "choose", "__interrupt__"
        ]
        snapshot = graph.get_state(config)
        assert snapshot.next == ("review",)
        assert "approved" not in snapshot.values
        print(thread_id, "等待", snapshot.next)
        result = graph.invoke(Command(resume=answer), config)
        assert result["status"] == expected
        print(thread_id, result["status"])

    missing = {"configurable": {"thread_id": "demo-missing"}, "recursion_limit": 10}
    result = graph.invoke({"record_id": "paper-007"}, missing)
    assert result["status"] == "not_found" and "excerpt" not in result
    print("demo-missing", result["status"])


if __name__ == "__main__":
    demo()
