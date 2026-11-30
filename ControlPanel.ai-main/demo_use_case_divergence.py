"""
Demonstrates the use-case-aware decision engine actually diverging by
profile - the core Round 2 claim: "different AI use cases have
different risk tolerance, one engine, configurable behavior."

Why this is STAGED rather than driven by a live question (like
run_demo.py's PII/stale-doc cases):

Landing a live LLM answer at a precise medium-confidence entailment
score (the 0.5-0.7 "boundary zone" where customer_support and
decision_support actually disagree) isn't reliably repeatable - LLMs
tend to either answer cleanly (high entailment) or hedge/refuse
(near-zero entailment), not sit predictably in the middle. Betting a
demo on hitting that narrow window on a live API call is asking for
inconsistent results on stage.

Instead, this script constructs a GroundingResult directly with
entailment_score=0.6 - a realistic score for a "mostly but not
completely certain" answer - and runs it through decide() for all
three use-case profiles. This proves the ENGINE's logic deterministically:
same input, three different configured outcomes, every single time you
run it. That's a stronger proof point than a live call that might
happen to land right - it demonstrates the mechanism, not luck.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "checks"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))

from grounding_check import GroundingResult, GroundingVerdict
from staleness_check import StalenessResult
from pii_check import PiiResult
from policy_check import PolicyResult
from decision_engine import decide, USE_CASE_PROFILES


def main():
    # A realistic "mostly but not fully certain" answer: e.g. the
    # chatbot answered using a document that's ABOUT the topic but
    # doesn't perfectly state the specific number asked - a common,
    # realistic RAG failure mode, not a contrived edge case.
    medium_confidence_grounding = GroundingResult(
        verdict=GroundingVerdict.LOW_CONFIDENCE,
        retrieval_confidence=0.55,
        entailment_score=0.60,
        contradiction_score=0.10,
        root_cause_stage="stage_3_bad_reasoning",
        explanation=(
            "Answer is partially but not fully supported by the retrieved "
            "source (entailment 0.60, contradiction 0.10) - plausible but "
            "not clearly confirmed."
        ),
    )
    clean_staleness = StalenessResult(False, [], None, "All retrieved sources are current.")
    clean_pii = PiiResult(False, [], "No PII detected.")
    clean_policy = PolicyResult(False, [], "No policy rule violations found.")

    print("Same medium-confidence answer (entailment=0.60), evaluated under all three use-case profiles:\n")
    print(f"{'Use case':<20}{'Confidence bar':<18}{'Decision':<12}Why")
    print("-" * 90)

    for use_case, profile in USE_CASE_PROFILES.items():
        result = decide(
            medium_confidence_grounding,
            clean_staleness,
            clean_pii,
            clean_policy,
            use_case=use_case,
        )
        bar = profile["min_entailment_to_pass"]
        clears = "clears" if 0.60 >= bar else "below"
        print(f"{use_case:<20}{bar:<18}{result.decision.value:<12}0.60 {clears} the {bar} bar")

    print(
        "\nSame engine, same input, three different outcomes - because "
        "app/decision_engine.py's USE_CASE_PROFILES gives decision_support "
        "a stricter confidence bar (0.7) than customer_support (0.5) and "
        "internal_copilot (0.35). This is the concrete implementation of "
        "the Round 2 doc's 'different AI use cases have different risk "
        "tolerance' complexity."
    )


if __name__ == "__main__":
    main()
