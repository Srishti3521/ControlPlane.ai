"""
Phase 1 - Step 1: Ingest policy documents into a local vector store.

Run this once (or whenever docs/ changes) to build the ChromaDB index
that the chatbot retrieves from.

Usage:
    python chatbot/ingest.py
"""
import os
import warnings
from pathlib import Path

# Disable ChromaDB telemetry
os.environ["ANONYMIZED_TELEMETRY"] = "False"

# Suppress LangChain deprecation warnings
warnings.filterwarnings("ignore", message=".*deprecated.*")
try:
    from langchain_core._api.deprecation import LangChainDeprecationWarning
    warnings.filterwarnings("ignore", category=LangChainDeprecationWarning)
except ImportError:
    pass

try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:
    from langchain_community.embeddings import HuggingFaceEmbeddings

try:
    from langchain_chroma import Chroma
except ImportError:
    from langchain_community.vectorstores import Chroma

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.docstore.document import Document

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
DB_DIR = Path(__file__).resolve().parent.parent / "chroma_db"

# Which files are "live" (retrievable in normal operation) vs kept only
# for the stale-document detection demo (Stage 2 root-cause tracing).
LIVE_DOCS = {
    "refund_policy.txt",
    "shipping_policy.txt",
    "privacy_policy.txt",
    "warranty_policy.txt",
}
# refund_policy_v1_outdated.txt is intentionally excluded from LIVE_DOCS.
# It's loaded separately by checks/staleness_check.py to simulate a scenario
# where an old document somehow re-enters the index (e.g. a bad re-sync).


def load_documents(include_outdated: bool = False):
    splitter = RecursiveCharacterTextSplitter(chunk_size=400, chunk_overlap=60)
    docs = []
    for path in DOCS_DIR.glob("*.txt"):
        if path.name not in LIVE_DOCS and not include_outdated:
            continue
        text = path.read_text()
        status = "OUTDATED" if "Status: OUTDATED" in text else "CURRENT"
        chunks = splitter.split_text(text)
        for i, chunk in enumerate(chunks):
            docs.append(
                Document(
                    page_content=chunk,
                    metadata={
                        "source": path.name,
                        "chunk_id": i,
                        "status": status,
                    },
                )
            )
    return docs


def build_index(include_outdated: bool = False):
    docs = load_documents(include_outdated=include_outdated)
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vectordb = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        persist_directory=str(DB_DIR),
    )
    vectordb.persist()
    print(f"Indexed {len(docs)} chunks from {len(set(d.metadata['source'] for d in docs))} documents.")
    return vectordb


def ingest_new_document(filename: str, content: str, status: str = "CURRENT"):
    """
    Dynamically add a new document into the ChromaDB vector index and save
    it to docs/ directory.
    """
    # Save file to docs dir
    file_path = DOCS_DIR / filename
    file_path.write_text(content, encoding="utf-8")
    
    # Split content
    splitter = RecursiveCharacterTextSplitter(chunk_size=400, chunk_overlap=60)
    chunks = splitter.split_text(content)
    
    docs = [
        Document(
            page_content=chunk,
            metadata={
                "source": filename,
                "chunk_id": i,
                "status": status,
            },
        )
        for i, chunk in enumerate(chunks)
    ]
    
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vectordb = Chroma(persist_directory=str(DB_DIR), embedding_function=embeddings)
    vectordb.add_documents(docs)
    vectordb.persist()
    print(f"Dynamically ingested '{filename}' with {len(docs)} chunks.")
    return len(docs)


def get_indexed_documents():
    """Return a list of document filenames found in the docs directory."""
    return [p.name for p in DOCS_DIR.glob("*.txt")]


if __name__ == "__main__":
    build_index(include_outdated=False)


