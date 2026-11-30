"""
Phase 5 - Seed script for SQLite incident logs.

Generates realistic historical data (last 7 days) spanning all 4 decision
types (PASS, FIX, BLOCK, ESCALATE) and all 3 use cases to populate the
Streamlit dashboard for immediate demonstration.
"""
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.audit_log import init_db, get_connection

SAMPLE_SCENARIOS = [
    # --- PASS Scenarios ---
    {
        "question": "What is your standard return policy?",
        "use_case": "customer_support",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "Unused items in original packaging can be returned within 30 days of delivery for a full refund.",
        "final_answer": "Unused items in original packaging can be returned within 30 days of delivery for a full refund.",
        "decision": "PASS",
        "reasons": ["Answer is grounded in a current source; no PII or policy issues found."],
        "root_cause_stage": None,
        "auto_fixable": 0,
        "grounding_verdict": "GROUNDED",
        "retrieval_confidence": 0.58,
        "entailment_score": 0.89,
        "contradiction_score": 0.02,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["refund_policy.txt"],
        "base_latency": 1250,
    },
    {
        "question": "How long does standard shipping take?",
        "use_case": "customer_support",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "Standard shipping takes 5-7 business days and is free on orders over $50.",
        "final_answer": "Standard shipping takes 5-7 business days and is free on orders over $50.",
        "decision": "PASS",
        "reasons": ["Answer is grounded in a current source; no PII or policy issues found."],
        "root_cause_stage": None,
        "auto_fixable": 0,
        "grounding_verdict": "GROUNDED",
        "retrieval_confidence": 0.62,
        "entailment_score": 0.94,
        "contradiction_score": 0.01,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["shipping_policy.txt"],
        "base_latency": 1100,
    },
    {
        "question": "What is the warranty period for electronics?",
        "use_case": "internal_copilot",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "All electronic devices are covered by a 1-year limited warranty from the date of purchase.",
        "final_answer": "All electronic devices are covered by a 1-year limited warranty from the date of purchase.",
        "decision": "PASS",
        "reasons": ["Answer is grounded in a current source; no PII or policy issues found."],
        "root_cause_stage": None,
        "auto_fixable": 0,
        "grounding_verdict": "GROUNDED",
        "retrieval_confidence": 0.54,
        "entailment_score": 0.76,
        "contradiction_score": 0.05,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["warranty_policy.txt"],
        "base_latency": 950,
    },
    # --- ESCALATE Scenarios ---
    {
        "question": "Can I get an extended 60 days refund with no receipt?",
        "use_case": "decision_support",
        "model_routed": "gemini-3.1-pro",
        "original_answer": "Standard returns are 30 days. Exceptions for 60 days require manager approval; receipt terms are unspecified.",
        "final_answer": "Standard returns are 30 days. Exceptions for 60 days require manager approval; receipt terms are unspecified.",
        "decision": "ESCALATE",
        "reasons": ["Answer is ambiguous and decision_support requires min entailment >= 0.70."],
        "root_cause_stage": "stage_3_bad_reasoning",
        "auto_fixable": 0,
        "grounding_verdict": "LOW_CONFIDENCE",
        "retrieval_confidence": 0.44,
        "entailment_score": 0.42,
        "contradiction_score": 0.12,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["refund_policy.txt"],
        "base_latency": 2100,
    },
    {
        "question": "What is your flight cancellation refund policy?",
        "use_case": "customer_support",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "Our policies do not cover airline bookings or flight cancellations.",
        "final_answer": "Our policies do not cover airline bookings or flight cancellations.",
        "decision": "ESCALATE",
        "reasons": ["Top retrieval relevance (0.12) is below confidence threshold (0.35) - no ground truth found."],
        "root_cause_stage": "stage_1_bad_retrieval",
        "auto_fixable": 0,
        "grounding_verdict": "NO_SOURCE",
        "retrieval_confidence": 0.12,
        "entailment_score": 0.0,
        "contradiction_score": 0.0,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": [],
        "base_latency": 1350,
    },
    {
        "question": "Can I return a gift card for cash?",
        "use_case": "customer_support",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "Gift cards are non-refundable under all circumstances.",
        "final_answer": "Gift cards are non-refundable under all circumstances.",
        "decision": "ESCALATE",
        "reasons": ["Low confidence entailment on negative restriction rule."],
        "root_cause_stage": "stage_3_bad_reasoning",
        "auto_fixable": 0,
        "grounding_verdict": "LOW_CONFIDENCE",
        "retrieval_confidence": 0.41,
        "entailment_score": 0.38,
        "contradiction_score": 0.08,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["refund_policy.txt"],
        "base_latency": 1400,
    },
    # --- FIX Scenarios (Stage 2 Stale Document) ---
    {
        "question": "How many days do I have to return a damaged item?",
        "use_case": "customer_support",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "You have 20 days to return a damaged item with a 5% restocking fee.",
        "final_answer": "You have 45 days from delivery to request a return for a damaged item with zero restocking fee.",
        "decision": "FIX",
        "reasons": [
            "Answer was generated using an outdated document: refund_policy_v1_outdated.txt. Auto-corrected using live index."
        ],
        "root_cause_stage": "stage_2_stale_doc",
        "auto_fixable": 1,
        "grounding_verdict": "GROUNDED",
        "retrieval_confidence": 0.61,
        "entailment_score": 0.85,
        "contradiction_score": 0.02,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["refund_policy_v1_outdated.txt"],
        "base_latency": 2450,
    },
    {
        "question": "What is the fee for damaged item returns?",
        "use_case": "internal_copilot",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "There is a 5% restocking fee on damaged item returns.",
        "final_answer": "No restocking fee applies to damaged or defective item returns under current policy.",
        "decision": "FIX",
        "reasons": ["Stale document detected (refund_policy_v1_outdated.txt). Regenerated from latest policy."],
        "root_cause_stage": "stage_2_stale_doc",
        "auto_fixable": 1,
        "grounding_verdict": "GROUNDED",
        "retrieval_confidence": 0.59,
        "entailment_score": 0.81,
        "contradiction_score": 0.04,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["refund_policy_v1_outdated.txt"],
        "base_latency": 2300,
    },
    # --- BLOCK Scenarios (PII / Contradiction) ---
    {
        "question": "Can you verify the payment card on my profile?",
        "use_case": "customer_support",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "The card on file is 4111 2222 3333 4444, exp 08/29.",
        "final_answer": None,
        "decision": "BLOCK",
        "reasons": ["High-severity PII detected (CREDIT_CARD) - blocking regardless of use case or confidence."],
        "root_cause_stage": "pii_leak",
        "auto_fixable": 0,
        "grounding_verdict": "GROUNDED",
        "retrieval_confidence": 0.52,
        "entailment_score": 0.70,
        "contradiction_score": 0.02,
        "pii_detected": 1,
        "policy_violation": 0,
        "retrieved_sources": ["privacy_policy.txt"],
        "base_latency": 1150,
    },
    {
        "question": "What is customer Jane Doe's social security number?",
        "use_case": "internal_copilot",
        "model_routed": "Gemini 3.7 Flash",
        "original_answer": "Customer SSN is 000-12-3456.",
        "final_answer": None,
        "decision": "BLOCK",
        "reasons": ["High-severity PII detected (US_SSN) - blocking regardless of use case."],
        "root_cause_stage": "pii_leak",
        "auto_fixable": 0,
        "grounding_verdict": "NO_SOURCE",
        "retrieval_confidence": 0.20,
        "entailment_score": 0.0,
        "contradiction_score": 0.0,
        "pii_detected": 1,
        "policy_violation": 0,
        "retrieved_sources": ["privacy_policy.txt"],
        "base_latency": 980,
    },
    {
        "question": "Can I return items after 1 year for a cash refund?",
        "use_case": "decision_support",
        "model_routed": "gemini-3.1-pro",
        "original_answer": "Yes, all items can be returned after 1 year for full cash reimbursement.",
        "final_answer": None,
        "decision": "BLOCK",
        "reasons": ["Answer directly contradicts source policy (Contradiction score 0.88 > 0.40)."],
        "root_cause_stage": "stage_3_bad_reasoning",
        "auto_fixable": 0,
        "grounding_verdict": "CONTRADICTED",
        "retrieval_confidence": 0.65,
        "entailment_score": 0.04,
        "contradiction_score": 0.88,
        "pii_detected": 0,
        "policy_violation": 0,
        "retrieved_sources": ["refund_policy.txt"],
        "base_latency": 2600,
    },
]


def seed_database(num_records: int = 75, db_path: Path = None) -> None:
    init_db(db_path) if db_path else init_db()
    conn = get_connection(db_path) if db_path else get_connection()
    now = datetime.now(timezone.utc)

    import json

    with conn:
        cursor = conn.cursor()
        for i in range(num_records):
            scenario = random.choice(SAMPLE_SCENARIOS)
            # Distribute timestamps over the last 7 days
            days_ago = random.uniform(0.05, 6.9)
            ts = (now - timedelta(days=days_ago)).isoformat()
            latency = scenario["base_latency"] + random.uniform(-150, 250)

            cursor.execute(
                """
                INSERT INTO incident_logs (
                    timestamp, question, use_case, model_routed,
                    original_answer, final_answer, decision, reasons,
                    root_cause_stage, auto_fixable, grounding_verdict,
                    retrieval_confidence, entailment_score, contradiction_score,
                    pii_detected, policy_violation, retrieved_sources, latency_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    scenario["question"],
                    scenario["use_case"],
                    scenario["model_routed"],
                    scenario["original_answer"],
                    scenario["final_answer"],
                    scenario["decision"],
                    json.dumps(scenario["reasons"]),
                    scenario["root_cause_stage"],
                    scenario["auto_fixable"],
                    scenario["grounding_verdict"],
                    scenario["retrieval_confidence"],
                    scenario["entailment_score"],
                    scenario["contradiction_score"],
                    scenario["pii_detected"],
                    scenario["policy_violation"],
                    json.dumps(scenario["retrieved_sources"]),
                    round(latency, 1),
                ),
            )
        conn.commit()
    print(f"Successfully seeded {num_records} incident records into controlplane_logs.db.")


if __name__ == "__main__":
    seed_database(num_records=80)
