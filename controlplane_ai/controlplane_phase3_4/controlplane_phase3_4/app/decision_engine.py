from dataclasses import dataclass
from enum import Enum


class Action(Enum):
    PASS = "pass"
    FIX = "fix"
    BLOCK = "block"
    ESCALATE = "escalate"


@dataclass
class CheckResult:
    grounding_score: float
    doc_relevance_score: float
    pii_detected: bool
    pii_confidence: float
    policy_violation: bool
    use_case: str  # "customer_support" | "internal_copilot" | "decision_support"


THRESHOLDS = {
    "customer_support": {"fix": 0.6, "escalate": 0.35},
    "internal_copilot": {"fix": 0.5, "escalate": 0.25},
    "decision_support": {"fix": 0.8, "escalate": 0.6},
}


def decide(check: CheckResult) -> tuple[Action, str]:
    if check.pii_detected and check.pii_confidence > 0.85:
        return Action.BLOCK, "High-confidence PII leak detected"

    if check.policy_violation:
        return Action.ESCALATE, "Policy rule triggered — human review required"

    t = THRESHOLDS[check.use_case]

    if check.grounding_score >= t["fix"]:
        return Action.PASS, "Sufficiently grounded"
    elif check.grounding_score >= t["escalate"]:
        return Action.FIX, "Attempting auto-correction from source doc"
    else:
        return Action.ESCALATE, "Grounding too low to auto-correct safely"


def trace_root_cause(grounding_score: float, doc_age_days: int, doc_relevance_score: float) -> str:
    if doc_relevance_score < 0.4:
        return "wrong_document_retrieved"
    if doc_age_days > 180:
        return "stale_document"
    if grounding_score < 0.5 and doc_relevance_score >= 0.4:
        return "model_misread_correct_source"
    return "unclear"


def auto_fix(question: str, original_answer: str, retrieved_doc: str) -> str:
    return f"[Auto-corrected from source] {retrieved_doc}"