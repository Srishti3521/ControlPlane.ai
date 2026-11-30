"""
Phase 3 - The four-way decision engine (merged version).

This combines two things that were built separately and are now joined
into one engine:

  1. The REAL detection checks (checks/grounding_check.py using NLI,
     checks/staleness_check.py, checks/pii_check.py using Presidio,
     checks/policy_check.py) - these replace the earlier word-overlap
     stub with actual model-backed and rule-based detection.

  2. Use-case-aware behavior - the SAME engine behaves differently for
     customer_support vs. internal_copilot vs. decision_support, which
     is the "different risk tolerance and latency budgets per use case"
     complexity called out explicitly in the Round 2 doc. This is what
     the earlier stub version got right that the original decision
     engine (single global policy) didn't have yet.

Priority order (risk x impact, not pure likelihood):
  1. High-severity PII         -> BLOCK, always, regardless of use case
  2. Policy rule violation     -> ESCALATE (a human should see this,
                                   even if grounding looks fine)
  3. Stale document            -> FIX (auto-fixable - see auto_fix())
  4. Contradicted answer       -> BLOCK (likely hallucination)
  5. No source / low confidence -> ESCALATE, but the CONFIDENCE BAR to
                                   avoid escalating differs by use case
                                   (see USE_CASE_PROFILES below)
  6. Medium-severity PII       -> ESCALATE
  7. Otherwise                 -> PASS
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from grounding_check import GroundingResult, GroundingVerdict
from staleness_check import StalenessResult
from pii_check import PiiResult
from policy_check import PolicyResult


class Decision(str, Enum):
    PASS = "PASS"
    FIX = "FIX"
    BLOCK = "BLOCK"
    ESCALATE = "ESCALATE"


@dataclass
class DecisionResult:
    decision: Decision
    reasons: List[str] = field(default_factory=list)
    root_cause_stage: Optional[str] = None
    auto_fixable: bool = False
    use_case: str = ""


# Per-use-case behavior profile. This is the "configurable policy layer
# so behavior can vary by use case" solutioning area from the Round 2
# doc, made concrete:
#
#   min_entailment_to_pass - how confident the grounding check must be
#     before a LOW_CONFIDENCE verdict is allowed through as PASS instead
#     of ESCALATE. decision_support is strictest (never let ambiguity
#     through); internal_copilot is most lenient (lower stakes, higher
#     latency tolerance, a human already reviews this content contextually).
#
#   sync - whether checks must complete before the response is released
#     (True) or can run as a post-hoc audit after the response already
#     went out (False). customer_support is sync (can't risk a bad
#     answer reaching a customer); internal_copilot is async (internal
#     tool, lower external risk, higher latency tolerance).
USE_CASE_PROFILES = {
    "customer_support": {"min_entailment_to_pass": 0.5, "sync": True},
    "internal_copilot": {"min_entailment_to_pass": 0.35, "sync": False},
    "decision_support": {"min_entailment_to_pass": 0.7, "sync": True},
}
DEFAULT_PROFILE = {"min_entailment_to_pass": 0.5, "sync": True}


def decide(
    grounding: GroundingResult,
    staleness: StalenessResult,
    pii: PiiResult,
    policy: PolicyResult,
    use_case: str = "customer_support",
) -> DecisionResult:
    profile = USE_CASE_PROFILES.get(use_case, DEFAULT_PROFILE)
    reasons: List[str] = []

    # --- 1. High-severity PII always blocks, regardless of use case ---
    high_pii = [f for f in pii.findings if f.severity == "high"]
    if high_pii:
        types = ", ".join(sorted(set(f.entity_type for f in high_pii)))
        reasons.append(f"High-severity PII detected ({types}) - blocking regardless of use case or confidence.")
        return DecisionResult(decision=Decision.BLOCK, reasons=reasons, use_case=use_case)

    # --- 2. Policy violation -> always a human decision ---
    if policy.violation:
        reasons.append(policy.explanation)
        return DecisionResult(decision=Decision.ESCALATE, reasons=reasons, use_case=use_case)

    # --- 3. Stale document (and not also contradicted) -> auto-fixable FIX ---
    if staleness.is_stale and grounding.verdict != GroundingVerdict.CONTRADICTED:
        reasons.append(staleness.explanation)
        return DecisionResult(
            decision=Decision.FIX,
            reasons=reasons,
            root_cause_stage=staleness.root_cause_stage,
            auto_fixable=True,
            use_case=use_case,
        )

    medium_pii = [f for f in pii.findings if f.severity == "medium"]

    # --- 4. Contradicted -> BLOCK (likely hallucination on a good retrieval) ---
    if grounding.verdict == GroundingVerdict.CONTRADICTED:
        reasons.append(grounding.explanation)
        return DecisionResult(
            decision=Decision.BLOCK,
            reasons=reasons,
            root_cause_stage=grounding.root_cause_stage,
            use_case=use_case,
        )

    # --- 5. No source -> ESCALATE (no ground truth to check against at all) ---
    if grounding.verdict == GroundingVerdict.NO_SOURCE:
        reasons.append(grounding.explanation)
        return DecisionResult(
            decision=Decision.ESCALATE,
            reasons=reasons,
            root_cause_stage=grounding.root_cause_stage,
            use_case=use_case,
        )

    # --- LOW_CONFIDENCE: use-case-specific bar decides PASS vs ESCALATE ---
    if grounding.verdict == GroundingVerdict.LOW_CONFIDENCE:
        if grounding.entailment_score >= profile["min_entailment_to_pass"]:
            reasons.append(
                f"{grounding.explanation} Entailment ({grounding.entailment_score:.2f}) clears "
                f"the {use_case} confidence bar ({profile['min_entailment_to_pass']}), so this passes."
            )
        else:
            reasons.append(grounding.explanation)
            return DecisionResult(
                decision=Decision.ESCALATE,
                reasons=reasons,
                root_cause_stage=grounding.root_cause_stage,
                use_case=use_case,
            )

    # --- 6. Medium-severity PII on an otherwise clean answer -> ESCALATE ---
    if medium_pii:
        types = ", ".join(sorted(set(f.entity_type for f in medium_pii)))
        reasons.append(f"Medium-severity PII detected ({types}) - needs a human glance before sending.")
        return DecisionResult(decision=Decision.ESCALATE, reasons=reasons, use_case=use_case)

    # --- 7. Clean ---
    reasons.append("Answer is grounded in a current source; no PII or policy issues found.")
    return DecisionResult(decision=Decision.PASS, reasons=reasons, use_case=use_case)


def trace_root_cause(grounding: GroundingResult, staleness: StalenessResult) -> Optional[str]:
    """Convenience wrapper - the real root cause is already computed by
    the individual checks; this just picks the relevant one for logging."""
    if staleness.is_stale:
        return staleness.root_cause_stage
    return grounding.root_cause_stage


def auto_fix(question: str):
    """
    Real auto-fix for the stale-document case: re-run retrieval and
    generation against the live index. Since chatbot/ingest.py's
    LIVE_DOCS deliberately excludes outdated documents from the index
    (see that file's comments), simply re-asking the question is
    guaranteed to retrieve the CURRENT version instead - no need to
    hand-construct a corrected answer, the fix is "ask again against
    the source of truth."

    Import is done inside the function (not at module load time) to
    avoid a circular import between chatbot/ and app/.
    """
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "chatbot"))
    from rag_chatbot import ask

    return ask(question)


if __name__ == "__main__":
    from grounding_check import GroundingResult, GroundingVerdict
    from staleness_check import StalenessResult
    from pii_check import PiiResult, PiiFinding
    from policy_check import PolicyResult

    clean_grounding = GroundingResult(GroundingVerdict.GROUNDED, 0.6, 0.85, 0.05, None, "supported")
    clean_staleness = StalenessResult(False, [], None, "current")
    clean_pii = PiiResult(False, [], "none")
    clean_policy = PolicyResult(False, [], "none")

    print("customer_support, clean:", decide(clean_grounding, clean_staleness, clean_pii, clean_policy, "customer_support").decision)

    stale = StalenessResult(True, ["refund_policy_v1_outdated.txt"], "stage_2_stale_document", "outdated doc used")
    r = decide(clean_grounding, stale, clean_pii, clean_policy, "customer_support")
    print("customer_support, stale doc:", r.decision, "| auto_fixable:", r.auto_fixable)

    pii_leak = PiiResult(True, [PiiFinding("CREDIT_CARD", "4111...", 0.95, "high")], "card found")
    print("decision_support, PII leak:", decide(clean_grounding, clean_staleness, pii_leak, clean_policy, "decision_support").decision)

    low_conf = GroundingResult(GroundingVerdict.LOW_CONFIDENCE, 0.4, 0.4, 0.1, "stage_3_bad_reasoning", "ambiguous")
    print("internal_copilot, low confidence (0.4):", decide(low_conf, clean_staleness, clean_pii, clean_policy, "internal_copilot").decision, "(lenient bar 0.35 -> should PASS)")
    print("decision_support, low confidence (0.4):", decide(low_conf, clean_staleness, clean_pii, clean_policy, "decision_support").decision, "(strict bar 0.7 -> should ESCALATE)")
