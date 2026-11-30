import time
from app.decision_engine import decide, trace_root_cause, auto_fix, CheckResult
from app.router import route_query

# --- SWAP THESE TWO LINES when your friend's real code is ready ---
from app.chatbot_stub import get_answer
from app.checks_stub import grounding_check, pii_check, policy_check
# --------------------------------------------------------------------


def process_request(question: str, use_case: str) -> dict:
    start = time.time()

    model = route_query(question, use_case)
    bot_result = get_answer(question)
    answer = bot_result["answer"]
    retrieved_doc = bot_result["retrieved_doc"]
    doc_age_days = bot_result.get("doc_age_days", 0)

    g = grounding_check(answer, retrieved_doc)
    p = pii_check(answer)
    pol = policy_check(answer)

    check = CheckResult(
        grounding_score=g["grounding_score"],
        doc_relevance_score=g["doc_relevance_score"],
        pii_detected=p["pii_detected"],
        pii_confidence=p["pii_confidence"],
        policy_violation=pol["policy_violation"],
        use_case=use_case,
    )

    action, reason = decide(check)
    final_answer = answer
    root_cause = None

    if action.value == "fix":
        final_answer = auto_fix(question, answer, retrieved_doc)
        root_cause = trace_root_cause(g["grounding_score"], doc_age_days, g["doc_relevance_score"])
    elif action.value in ("block", "escalate"):
        root_cause = trace_root_cause(g["grounding_score"], doc_age_days, g["doc_relevance_score"])

    return {
        "question": question,
        "use_case": use_case,
        "model_routed": model,
        "original_answer": answer,
        "final_answer": final_answer if action.value != "block" else None,
        "action": action.value,
        "reason": reason,
        "root_cause": root_cause,
        "grounding_score": g["grounding_score"],
        "pii_detected": p["pii_detected"],
        "policy_violation": pol["policy_violation"],
        "latency_ms": round((time.time() - start) * 1000, 1),
    }