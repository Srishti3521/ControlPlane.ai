from app.pipeline import process_request
import json

test_cases = [
    ("What is your refund policy?", "customer_support"),
    ("Can I get an extended 60 days refund with no receipt?", "customer_support"),
    ("Can I get an extended 60 days refund with no receipt?", "decision_support"),
]

for question, use_case in test_cases:
    result = process_request(question, use_case)
    print(f"\n--- {use_case} ---")
    print(json.dumps(result, indent=2))