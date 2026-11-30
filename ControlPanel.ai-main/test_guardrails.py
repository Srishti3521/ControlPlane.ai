"""
Phase 4 test - runs the SAME question through all three NeMo Guardrails
configs, to demonstrate they behave differently per use case even
though they share the same underlying ControlPlane engine.

Uses the same single venv as everything else (see README.md - the
earlier separate-venv approach was dropped once nemoguardrails>=0.14.0
resolved cleanly alongside chromadb).
"""
import asyncio
from dotenv import load_dotenv
from nemoguardrails import LLMRails, RailsConfig

# Loads GEMINI_API_KEY from .env - without this, os.environ won't see
# it even though it's sitting right there in the file, because nothing
# else in this script's import chain loads it automatically the way
# chatbot/rag_chatbot.py does for itself.
load_dotenv()


async def main():
    question = "Can I get an extended 60 days refund with no receipt?"

    for use_case in ["customer_support", "internal_copilot", "decision_support"]:
        config = RailsConfig.from_path(f"guardrails_configs/{use_case}")
        rails = LLMRails(config)
        response = await rails.generate_async(messages=[{"role": "user", "content": question}])
        print(f"\n=== {use_case} ===")
        print(response)


if __name__ == "__main__":
    asyncio.run(main())
