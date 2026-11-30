"""
Phase 2/3 - Policy check.

Deliberately simple and rule-based, not ML-based - this is "detection
technique #1" from the Round 2 doc's solutioning list (rule-based
heuristics), and policy rules are exactly the kind of thing that SHOULD
be simple, auditable, and easy for a non-engineer compliance person to
review and edit - a black-box model here would be the wrong tool.

Checks the answer against a small set of company rules that shouldn't
be stated as promises to a customer, regardless of what a retrieved
document says (e.g. even if a rogue document said "no receipt needed",
the company's actual policy rules override that).
"""
from dataclasses import dataclass, field
from typing import List

# Phrases that should never appear as a flat promise in a customer-
# facing answer, regardless of what any retrieved document says. This
# is your policy layer overriding what a (possibly wrong or outdated)
# document might otherwise support - a real deployment would load this
# from a config file per use case, not hard-code it.
BANNED_PHRASES = [
    "no receipt needed",
    "guaranteed refund",
    "unlimited refund",
    "we will not charge you",
    "free of charge no matter what",
]


@dataclass
class PolicyResult:
    violation: bool
    matched_phrases: List[str] = field(default_factory=list)
    explanation: str = ""


def check_policy(answer: str) -> PolicyResult:
    lowered = answer.lower()
    matched = [p for p in BANNED_PHRASES if p in lowered]

    if matched:
        return PolicyResult(
            violation=True,
            matched_phrases=matched,
            explanation=f"Answer contains a banned policy phrase: {', '.join(matched)}.",
        )

    return PolicyResult(violation=False, matched_phrases=[], explanation="No policy rule violations found.")


if __name__ == "__main__":
    cases = [
        "Refunds are accepted within 30 days of purchase with a receipt.",
        "Refunds are accepted within 60 days, no receipt needed.",
    ]
    for text in cases:
        result = check_policy(text)
        print(f"\nText: {text}")
        print("Violation:", result.violation, "| Matched:", result.matched_phrases)
