"""
Phase 2 - Staleness check.

Stage 2 of root-cause tracing: the right document was found (retrieval
worked), but is it the CURRENT version? Pure metadata check - no model
call needed, so this is cheap and instant (runs on every request, part
of the "fast checks first" cascading design).

In the demo scenario, refund_policy_v1_outdated.txt is deliberately kept
out of the live index (see chatbot/ingest.py) - this check is what would
catch it if it ever DID end up in the index (e.g. a bad re-sync job pushed
an old file back in), which is a realistic failure mode in real
enterprises with multiple data pipelines feeding the same knowledge base.
"""
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class StalenessResult:
    is_stale: bool
    stale_sources: List[str]
    root_cause_stage: Optional[str]
    explanation: str


def check_staleness(retrieved_sources: List[str], retrieved_statuses: List[str]) -> StalenessResult:
    stale = [
        src for src, status in zip(retrieved_sources, retrieved_statuses)
        if status.upper() == "OUTDATED"
    ]

    if stale:
        return StalenessResult(
            is_stale=True,
            stale_sources=stale,
            root_cause_stage="stage_2_stale_document",
            explanation=(
                f"Answer was generated using an outdated document: "
                f"{', '.join(stale)}. Retrieval itself worked correctly - "
                f"the issue is the source's currency, not the search. "
                f"This is the safe-to-auto-fix case: re-retrieve from the "
                f"current version and regenerate."
            ),
        )

    return StalenessResult(
        is_stale=False,
        stale_sources=[],
        root_cause_stage=None,
        explanation="All retrieved sources are current.",
    )


if __name__ == "__main__":
    # Simulates the case where an old doc somehow re-enters the index.
    result = check_staleness(
        retrieved_sources=["refund_policy_v1_outdated.txt"],
        retrieved_statuses=["OUTDATED"],
    )
    print("Is stale:", result.is_stale)
    print("Root cause stage:", result.root_cause_stage)
    print("Explanation:", result.explanation)

    result2 = check_staleness(
        retrieved_sources=["refund_policy.txt"],
        retrieved_statuses=["CURRENT"],
    )
    print("\nIs stale:", result2.is_stale)
    print("Explanation:", result2.explanation)
