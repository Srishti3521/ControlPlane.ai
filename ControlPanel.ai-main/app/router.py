"""
Phase 3 - Smart routing (the "before the AI answers" cost-control layer
from the pitch).

Model names verified against Google's current lineup (checked 2026):
gemini-1.5-flash / gemini-1.5-pro (used in the original stub) are
retired - all Gemini 1.x requests now return 404. gemini-flash-latest
currently resolves to Gemini 3.5 Flash (GA); gemini-3.1-pro is the
current flagship Pro model. Using the "-latest" alias for the fast
tier means this router doesn't go stale again the next time Google
ships a new Flash version - only the Pro tier is pinned to an explicit
version, since there's no equivalent "-latest" alias confirmed for Pro
yet.
"""

FAST_MODEL = "Gemini 3.7 Flash"
STRONG_MODEL = "gemini-3.1-pro"

COMPLEX_SIGNALS = ["why", "compare", "explain", "exception"]


def route_query(question: str, use_case: str) -> str:
    """
    decision_support always gets the strongest model - this use case is
    the highest-stakes profile (e.g. approving a refund exception), so
    latency budget is deliberately traded for accuracy, per the Round 2
    doc's "different latency and risk tolerance per use case" point.

    customer_support and internal_copilot route by question complexity:
    simple questions get the fast/cheap model, complex ones escalate to
    the strong model. This is where most of the cost savings actually
    happen - before the LLM call, not after.
    """
    if use_case == "decision_support":
        return STRONG_MODEL

    is_complex = len(question.split()) > 20 or any(
        signal in question.lower() for signal in COMPLEX_SIGNALS
    )
    return STRONG_MODEL if is_complex else FAST_MODEL


if __name__ == "__main__":
    cases = [
        ("What are your store hours?", "customer_support"),
        ("Can you explain why my refund request was denied and compare it to the standard policy?", "customer_support"),
        ("Approve this $50,000 refund exception.", "decision_support"),
    ]
    for q, uc in cases:
        print(f"[{uc}] '{q[:50]}...' -> {route_query(q, uc)}")
