# TEMPORARY STUB — replace with your friend's real chatbot function later.
# Must keep returning the same dict shape: answer, retrieved_doc, doc_age_days

def get_answer(question: str) -> dict:
    if "60 days" in question or "no receipt" in question:
        answer = "Refunds are accepted within 60 days of purchase, no receipt needed."
    else:
        answer = "Refunds are accepted within 30 days of purchase with a receipt."

    return {
        "answer": answer,
        "retrieved_doc": "Refunds are accepted within 30 days of purchase with a receipt.",
        "doc_age_days": 45,
    }