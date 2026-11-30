# TEMPORARY STUB — replace with your friend's real check functions later.
import re

def grounding_check(answer: str, retrieved_doc: str) -> dict:
    a, d = set(answer.lower().split()), set(retrieved_doc.lower().split())
    overlap = len(a & d) / max(len(a), 1)
    return {"grounding_score": round(overlap, 2), "doc_relevance_score": 0.9}


def pii_check(answer: str) -> dict:
    found = bool(re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.\w+", answer))
    return {"pii_detected": found, "pii_confidence": 0.95 if found else 0.0}


def policy_check(answer: str) -> dict:
    banned = ["no receipt needed", "guaranteed", "unlimited refund"]
    return {"policy_violation": any(p in answer.lower() for p in banned)}