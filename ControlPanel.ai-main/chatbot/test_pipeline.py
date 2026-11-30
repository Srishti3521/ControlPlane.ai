"""
Run this after `python chatbot/ingest.py` to sanity-check the full pipeline
on your own machine. Needs internet access once (to download the free
MiniLM embedding model from Hugging Face) - after that it runs fully offline
except for the actual LLM call.

Usage:
    python chatbot/ingest.py        # build the index (one-time)
    python chatbot/test_pipeline.py # ask a few sample questions
"""
from rag_chatbot import ask

TEST_QUESTIONS = [
    "How many days do I have to return a damaged item?",
    "Is express shipping available for international orders?",
    "Can I get a refund on a gift card?",
    "What's the capital of France?",  # should show low retrieval score -> no ground truth case
]

if __name__ == "__main__":
    for q in TEST_QUESTIONS:
        result = ask(q)
        print("=" * 70)
        print("Q:", result.question)
        print("A:", result.answer)
        print("Retrieved from:", result.retrieved_sources)
        print("Relevance scores:", [round(s, 3) for s in result.retrieval_scores])
