"""
Phase 1 - Step 2: The RAG chatbot itself.

This is the "thing being monitored." It answers customer questions using
only the retrieved policy chunks - and importantly, it returns the raw
retrieved context alongside the answer, because ControlPlane needs that
context to run its grounding / root-cause checks later.

Uses Gemini by default (free tier, no billing setup needed). Set
GEMINI_API_KEY in your .env file. OpenAI still works as a fallback if you
set OPENAI_API_KEY instead - see llm_call() below.
"""
import os
import time
import logging
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

# Disable ChromaDB telemetry (prevents PostHog capture() argument errors)
os.environ["ANONYMIZED_TELEMETRY"] = "False"
logging.getLogger("chromadb").setLevel(logging.ERROR)
logging.getLogger("posthog").setLevel(logging.CRITICAL)
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)

# Suppress LangChain warnings
warnings.filterwarnings("ignore", message=".*deprecated.*")
warnings.filterwarnings("ignore", message=".*Relevance scores must be between.*", category=UserWarning)
try:
    from langchain_core._api.deprecation import LangChainDeprecationWarning
    warnings.filterwarnings("ignore", category=LangChainDeprecationWarning)
except ImportError:
    pass

# Suppress Google GenAI AFC warnings
logging.getLogger("google_genai").setLevel(logging.ERROR)
logging.getLogger("google_genai.models").setLevel(logging.ERROR)

try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:
    from langchain_community.embeddings import HuggingFaceEmbeddings

try:
    from langchain_chroma import Chroma
except ImportError:
    from langchain_community.vectorstores import Chroma

# Loads OPENAI_API_KEY (and any other vars) from a .env file in the project
# root, so you don't have to `export`/`set` it manually every session.
load_dotenv()

DB_DIR = Path(__file__).resolve().parent.parent / "chroma_db"

SYSTEM_PROMPT = """You are a customer support assistant. Answer the customer's
question using ONLY the policy excerpts provided below. If the excerpts don't
contain enough information to answer confidently, say so explicitly rather
than guessing. Provide a direct, concise answer without meta-prefixes like
"Based on the policy excerpts provided".

Policy excerpts:
{context}

Customer question: {question}

Answer:"""


@dataclass
class RagResult:
    question: str
    answer: str
    retrieved_chunks: List[str]
    retrieved_sources: List[str]
    retrieval_scores: List[float]
    # Doc-level status metadata (e.g. "CURRENT" / "OUTDATED"), needed for
    # the Phase 2 staleness / root-cause check.
    retrieved_statuses: List[str] = field(default_factory=list)


def get_vectordb():
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    return Chroma(persist_directory=str(DB_DIR), embedding_function=embeddings)


def llm_call(prompt: str) -> str:
    """
    Pluggable LLM call. Tries Gemini first (GEMINI_API_KEY), then OpenAI
    (OPENAI_API_KEY) as a fallback if you switch later. Gemini has a
    genuinely free tier (no billing setup required), which is why it's
    the default here.

    Tries two Gemini models in order (gemini-flash-latest, then
    gemini-2.5-flash as a backup), each with a short automatic retry for
    the transient 503 "high demand" error - this is a server-side
    overload, not a bug in your key or setup, and retrying after a few
    seconds (or trying a different model) usually succeeds.
    """
    if os.getenv("GEMINI_API_KEY"):
        from google import genai
        from google.genai import errors

        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

        # Three candidates, in order of preference. If the SDK/API
        # rejects one model name outright (ClientError, e.g. a stale
        # "-latest" alias an older SDK doesn't resolve correctly) or the
        # model is temporarily overloaded (ServerError 503), we move to
        # the next one rather than failing the whole call.
        models_to_try = [
            "gemini-3.5-flash-lite",
            "gemini-3.6-flash",
            "gemini-3.5-flash",
        ]
        last_error = None
        for model_name in models_to_try:
            model_failed_hard = False
            for attempt in range(3):
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                    )
                    return resp.text
                except errors.ServerError as e:
                    last_error = e
                    if attempt < 2:
                        wait = 3 * (attempt + 1)
                        print(f"[{model_name} overloaded, retrying in {wait}s...]")
                        time.sleep(wait)
                except errors.ClientError as e:
                    last_error = e
                    print(f"[{model_name} rejected the request ({e}), trying next model...]")
                    model_failed_hard = True
                    break
                except Exception as e:
                    last_error = e
                    if attempt < 2:
                        wait = 2 * (attempt + 1)
                        print(f"[{model_name} network retry ({e}), retrying in {wait}s...]")
                        time.sleep(wait)
                    else:
                        print(f"[{model_name} failed with {e}, trying next model...]")
            if not model_failed_hard:
                print(f"[{model_name} still unavailable after 3 attempts, trying next model...]")
        raise last_error

    if os.getenv("OPENAI_API_KEY"):
        from openai import OpenAI

        client = OpenAI()
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        return resp.choices[0].message.content

    # Fallback stub so the pipeline is runnable end-to-end without an API key
    # (useful for testing the ControlPlane checks in isolation).
    return "[NO LLM CONFIGURED] Set GEMINI_API_KEY or OPENAI_API_KEY to get a real answer here."


def ask(question: str, k: int = 3) -> RagResult:
    vectordb = get_vectordb()
    results = vectordb.similarity_search_with_relevance_scores(question, k=k)

    chunks = [doc.page_content for doc, _ in results]
    sources = [doc.metadata.get("source", "unknown") for doc, _ in results]
    statuses = [doc.metadata.get("status", "UNKNOWN") for doc, _ in results]
    # Relevance scores from Chroma's default embedding distance can come
    # back negative for genuinely irrelevant matches (not just "low") -
    # clip to 0 so downstream checks treat negative the same as "no match",
    # rather than as a valid (if poor) confidence value.
    scores = [max(0.0, score) for _, score in results]

    context = "\n\n".join(chunks) if chunks else "(no relevant policy excerpt found)"
    prompt = SYSTEM_PROMPT.format(context=context, question=question)
    answer = llm_call(prompt)

    return RagResult(
        question=question,
        answer=answer,
        retrieved_chunks=chunks,
        retrieved_sources=sources,
        retrieval_scores=scores,
        retrieved_statuses=statuses,
    )


if __name__ == "__main__":
    result = ask("How many days do I have to return a damaged item?")
    print("Q:", result.question)
    print("A:", result.answer)
    print("Sources:", result.retrieved_sources)
    print("Statuses:", result.retrieved_statuses)
    print("Scores:", result.retrieval_scores)
