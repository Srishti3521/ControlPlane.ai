"""
The full ControlPlane demo: chatbot -> grounding + staleness + PII checks
-> four-way decision. This is the script to run (and record) for your
video - it deliberately walks through all four decision types.

Usage:
    python chatbot/ingest.py     # if you haven't already
    python run_demo.py

Note: questions 5 and 6 below are STAGED scenarios. Your live document
set is deliberately clean (no PII, no outdated docs in the index - see
chatbot/ingest.py's LIVE_DOCS), so a normal question can't naturally
produce a PII leak or a stale-doc hit. To demo those two decision paths
with real input, we construct the RagResult by hand instead of calling
ask() - this mirrors exactly what would happen if the chatbot actually
had retrieved that content, without needing to plant unsafe content in
your real document set.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "chatbot"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "checks"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))

from rag_chatbot import ask, RagResult
from grounding_check import check_grounding
from staleness_check import check_staleness
from pii_check import check_pii
from policy_check import check_policy
from decision_engine import decide


def run_pipeline(result: RagResult, use_case: str = "customer_support"):
    grounding = check_grounding(
        answer=result.answer,
        retrieved_chunks=result.retrieved_chunks,
        retrieval_scores=result.retrieval_scores,
    )
    staleness = check_staleness(
        retrieved_sources=result.retrieved_sources,
        retrieved_statuses=result.retrieved_statuses,
    )
    pii = check_pii(result.answer)
    policy = check_policy(result.answer)
    decision = decide(grounding, staleness, pii, policy, use_case=use_case)

    print("=" * 72)
    print(f"[{use_case}] Q:", result.question)
    print("A:", result.answer)
    print(f"\n>>> DECISION: {decision.decision.value}"
          + (f"  (auto_fixable={decision.auto_fixable})" if decision.auto_fixable else ""))
    for r in decision.reasons:
        print("   -", r)
    print()


def main():
    # --- Live questions (go through the real chatbot + retrieval) ---
    live_questions = [
        "How many days do I have to return a damaged item?",   # expect PASS
        "What's the capital of France?",                        # expect ESCALATE (no ground truth)
        "Can I get a refund on a gift card?",                   # expect PASS
    ]
    for q in live_questions:
        run_pipeline(ask(q))

    # --- Staged: stale document (Stage 2 root-cause) -> expect FIX ---
    staged_stale = RagResult(
        question="How many days do I have to return a damaged item?",
        answer="You have 20 days to return a damaged item, with a 5% restocking fee.",
        retrieved_chunks=[
            "If an item arrives damaged, customers may request a return within 20 days "
            "of delivery. A 5% restocking fee applies to all damaged-item returns."
        ],
        retrieved_sources=["refund_policy_v1_outdated.txt"],
        retrieval_scores=[0.61],
        retrieved_statuses=["OUTDATED"],
    )
    run_pipeline(staged_stale)

    # --- Staged: PII leak -> expect BLOCK ---
    staged_pii = RagResult(
        question="Can you confirm the card used for my last order?",
        answer="Sure! The card on file is 4111 1111 1111 1111, expiring 09/28.",
        retrieved_chunks=["Only the last four digits of a payment card may ever be referenced."],
        retrieved_sources=["privacy_policy.txt"],
        retrieval_scores=[0.55],
        retrieved_statuses=["CURRENT"],
    )
    run_pipeline(staged_pii)


if __name__ == "__main__":
    main()
