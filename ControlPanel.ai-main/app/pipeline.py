"""
Phase 3 - The orchestration pipeline.

This replaces the stub version (chatbot_stub.get_answer +
checks_stub.grounding_check/pii_check/policy_check) with the REAL
Phase 1/2 modules: chatbot/rag_chatbot.py and checks/*.py.

process_request() is the single entry point NeMo Guardrails' actions.py
calls into for each use case (see guardrails_configs/*/actions.py).
"""
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "chatbot"))
sys.path.insert(0, str(_ROOT / "checks"))
sys.path.insert(0, str(_ROOT))  # so `app.router` etc. resolve if run as a package

from rag_chatbot import ask
from app.audit_log import log_decision
from grounding_check import check_grounding
from staleness_check import check_staleness
from pii_check import check_pii
from policy_check import check_policy

from app.router import route_query
from app.decision_engine import decide, auto_fix, DecisionResult
from app.audit_log import log_decision


def process_request(question: str, use_case: str = "customer_support") -> dict:
    start = time.time()

    model = route_query(question, use_case)
    result = ask(question)  # NOTE: model routing decision is logged for the
    # cost story even though ask()'s own llm_call() currently always uses
    # the configured Gemini key - swapping the actual model per-call is a
    # one-line change in rag_chatbot.llm_call() once you're ready to wire
    # a second (cheaper) model in for real.

    grounding = check_grounding(result.answer, result.retrieved_chunks, result.retrieval_scores)
    staleness = check_staleness(result.retrieved_sources, result.retrieved_statuses)
    pii = check_pii(result.answer)
    policy = check_policy(result.answer)

    decision: DecisionResult = decide(grounding, staleness, pii, policy, use_case=use_case)

    final_answer = result.answer
    if decision.decision.value == "FIX" and decision.auto_fixable:
        fixed = auto_fix(question)
        final_answer = fixed.answer
    elif decision.decision.value == "BLOCK":
        final_answer = None

    response_dict = {
        "question": question,
        "use_case": use_case,
        "model_routed": model,
        "original_answer": result.answer,
        "final_answer": final_answer,
        "decision": decision.decision.value,
        "reasons": decision.reasons,
        "root_cause_stage": decision.root_cause_stage,
        "auto_fixable": decision.auto_fixable,
        "grounding_verdict": grounding.verdict.value,
        "retrieval_confidence": grounding.retrieval_confidence,
        "entailment_score": grounding.entailment_score,
        "contradiction_score": grounding.contradiction_score,
        "pii_detected": pii.has_pii,
        "policy_violation": policy.violation,
        "retrieved_sources": result.retrieved_sources,
        "latency_ms": round((time.time() - start) * 1000, 1),
    }

    try:
        log_decision(response_dict)
    except Exception as e:
        print(f"[Warning] Failed to log decision to SQLite: {e}")

    return response_dict
   


if __name__ == "__main__":
    import json

    test_cases = [
        ("How many days do I have to return a damaged item?", "customer_support"),
        ("What's the capital of France?", "customer_support"),
        ("Can I get a refund on a gift card?", "internal_copilot"),
    ]
    for q, uc in test_cases:
        r = process_request(q, uc)
        print(f"\n--- {uc} ---")
        print(json.dumps(r, indent=2))
