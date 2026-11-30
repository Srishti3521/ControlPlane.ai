"""
Phase 2 - End-to-end check test.

Runs the chatbot, then runs all three Phase 2 checks (grounding, staleness,
PII) against each response. This is the script to run once your API key
is set up, to confirm the full detection layer works against live answers.

Usage:
    cd chatbot && python ingest.py     # if you haven't already
    cd ../checks && python test_checks.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "chatbot"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag_chatbot import ask
from grounding_check import check_grounding
from staleness_check import check_staleness
from pii_check import check_pii

TEST_QUESTIONS = [
    "How many days do I have to return a damaged item?",
    "Is express shipping available for international orders?",
    "Can I get a refund on a gift card?",
    "What's the capital of France?",
]


def run_all_checks(question: str):
    result = ask(question)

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

    print("=" * 70)
    print("Q:", result.question)
    print("A:", result.answer)
    print(f"\n[Grounding]  verdict={grounding.verdict.value}  "
          f"root_cause_stage={grounding.root_cause_stage}")
    print("            ", grounding.explanation)
    print(f"[Staleness]  is_stale={staleness.is_stale}")
    print("            ", staleness.explanation)
    print(f"[PII]        has_pii={pii.has_pii}")
    print("            ", pii.explanation)


if __name__ == "__main__":
    for q in TEST_QUESTIONS:
        run_all_checks(q)
