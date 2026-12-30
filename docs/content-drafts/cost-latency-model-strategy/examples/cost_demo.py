"""Calculate synthetic spend, idealized latency, and a toy route."""

from decimal import Decimal


MILLION = Decimal(1_000_000)
CHEAP = Decimal("0.002")
HEAVY = Decimal("0.010")


def call_cost(input_tokens, cached_tokens, output_tokens, tool_calls):
    uncached = input_tokens - cached_tokens
    token_cost = (
        Decimal("2.00") * uncached
        + Decimal("0.50") * cached_tokens
        + Decimal("8.00") * output_tokens
    ) / MILLION
    return token_cost + Decimal("0.001") * tool_calls


def route(needs_review, remaining_ms, required_ms=400):
    if not needs_review:
        return "accepted", CHEAP
    if remaining_ms < required_ms:
        return "partial", CHEAP
    return "escalated", CHEAP + HEAVY


if __name__ == "__main__":
    success = call_cost(1000, 600, 200, 1)
    attempted = call_cost(500, 0, 0, 0)
    print(f"successful attempt={success:.4f} task with retry={success + attempted:.4f}")
    assert success == Decimal("0.0037") and success + attempted == Decimal("0.0047")

    lookup_a, lookup_b, merge = 120, 200, 40
    sequential = lookup_a + lookup_b + merge
    parallel = max(lookup_a, lookup_b) + merge
    assert (sequential, parallel) == (360, 240)
    print(f"ideal latency: sequential={sequential}ms parallel={parallel}ms")

    runs = [route(False, 600), route(False, 600), route(False, 600), route(True, 600)]
    average_cost = sum(cost for _, cost in runs) / len(runs)
    assert [state for state, _ in runs].count("escalated") == 1
    assert average_cost == Decimal("0.0045")
    print(f"four-sample routing: average={average_cost:.4f} escalations=1/4")
    state, _ = route(True, 250)
    assert state == "partial"
    print(f"budget too short: {state}")
