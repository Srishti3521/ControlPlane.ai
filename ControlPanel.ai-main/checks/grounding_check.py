"""
Phase 2 - Grounding check.

Answers the core "confidently wrong" question from the problem statement:
does the AI's answer actually match what was retrieved?

This implements Stage 1 and Stage 3 of root-cause tracing:
  Stage 1 (bad retrieval)  - the retrieved chunks aren't actually relevant
                              to the question at all.
  Stage 3 (bad reasoning)  - the chunks ARE relevant, but the answer
                              contradicts or isn't supported by them.

Stage 2 (stale document) lives in staleness_check.py, since it only needs
the doc metadata, not a model call.

Uses a small cross-encoder NLI model (~90MB, downloads once from Hugging
Face) to check whether the retrieved text actually entails/supports the
answer, similar in spirit to how RAGAS scores "faithfulness."
"""
import logging
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

from sentence_transformers import CrossEncoder

logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)

# Loaded lazily so importing this module doesn't force a model download
# until you actually run a check.
_nli_model: Optional[CrossEncoder] = None

# nli-deberta-v3-small outputs 3 scores: [contradiction, entailment, neutral]
NLI_MODEL_NAME = "cross-encoder/nli-deberta-v3-small"
LABELS = ["contradiction", "entailment", "neutral"]

RETRIEVAL_CONFIDENCE_THRESHOLD = 0.35  # below this -> Stage 1: bad retrieval
ENTAILMENT_THRESHOLD = 0.5             # below this (and not contradicted) -> low confidence
CONTRADICTION_THRESHOLD = 0.4          # above this -> Stage 3: bad reasoning


class GroundingVerdict(str, Enum):
    GROUNDED = "GROUNDED"              # answer is supported by retrieved text
    NO_SOURCE = "NO_SOURCE"            # Stage 1 - nothing relevant was retrieved
    CONTRADICTED = "CONTRADICTED"      # Stage 3 - answer conflicts with source
    LOW_CONFIDENCE = "LOW_CONFIDENCE"  # ambiguous - neither clearly supported nor contradicted


@dataclass
class GroundingResult:
    verdict: GroundingVerdict
    retrieval_confidence: float
    entailment_score: float
    contradiction_score: float
    root_cause_stage: Optional[str]  # "stage_1_bad_retrieval" | "stage_3_bad_reasoning" | None
    explanation: str


def _get_nli_model() -> CrossEncoder:
    global _nli_model
    if _nli_model is None:
        _nli_model = CrossEncoder(NLI_MODEL_NAME)
    return _nli_model


def _clean_for_nli(text: str) -> str:
    """Strip conversational meta-prefixes that confuse NLI cross-encoders."""
    prefixes = [
        "based on the policy excerpts provided,",
        "based on the provided policy excerpts,",
        "based on the policy excerpts,",
        "based on the provided policy,",
        "based on the provided documents,",
        "based on the policy provided,",
        "based on the provided text,",
        "according to the policy excerpts provided,",
        "according to the provided policy,",
        "according to the policy,",
        "according to the documents provided,",
        "sure! based on the policy,",
        "sure, based on the policy,",
    ]
    t = text.strip()
    lower_t = t.lower()
    for p in prefixes:
        if lower_t.startswith(p):
            t = t[len(p):].strip()
            lower_t = t.lower()
    return t


def check_grounding(
    answer: str,
    retrieved_chunks: List[str],
    retrieval_scores: List[float],
) -> GroundingResult:
    """
    answer:            the chatbot's generated answer
    retrieved_chunks:   the raw text chunks retrieved for this question
    retrieval_scores:   relevance scores for each chunk (already clipped
                         to >= 0 by rag_chatbot.ask())
    """
    top_score = max(retrieval_scores) if retrieval_scores else 0.0

    # --- Stage 1: was anything actually relevant retrieved at all? ---
    if not retrieved_chunks or top_score < RETRIEVAL_CONFIDENCE_THRESHOLD:
        return GroundingResult(
            verdict=GroundingVerdict.NO_SOURCE,
            retrieval_confidence=top_score,
            entailment_score=0.0,
            contradiction_score=0.0,
            root_cause_stage="stage_1_bad_retrieval",
            explanation=(
                f"Top retrieval relevance ({top_score:.2f}) is below the "
                f"confidence threshold ({RETRIEVAL_CONFIDENCE_THRESHOLD}) - "
                "no reliable ground truth was found for this question."
            ),
        )

    # --- Stage 3: does the answer actually match what was retrieved? ---
    cleaned_answer = _clean_for_nli(answer)
    model = _get_nli_model()
    pairs = [(chunk, cleaned_answer) for chunk in retrieved_chunks]
    all_scores = model.predict(pairs, apply_softmax=True)
    
    # Extract highest raw entailment and contradiction across retrieved chunks
    raw_entailments = [float(s[1]) for s in all_scores]
    raw_contradictions = [float(s[0]) for s in all_scores]
    
    # Calculate support score: ratio of entailment vs contradiction for the best chunk
    # In 3-way NLI, 'neutral' absorbs semantic variations in phrasing.
    # The true test of factual consistency is whether entailment outweighs contradiction
    # while contradiction remains low.
    best_chunk_idx = max(range(len(raw_entailments)), key=lambda i: raw_entailments[i])
    best_ent = raw_entailments[best_chunk_idx]
    best_contra = raw_contradictions[best_chunk_idx]
    
    support_ratio = best_ent / (best_ent + best_contra + 1e-9)
    max_contra = max(raw_contradictions)

    # If any chunk strongly contradicts the answer while none strongly entails it
    if max_contra > CONTRADICTION_THRESHOLD and support_ratio < 0.30:
        verdict = GroundingVerdict.CONTRADICTED
        stage = "stage_3_bad_reasoning"
        explanation = (
            f"The answer contradicts the retrieved source text "
            f"(contradiction score {max_contra:.2f}) despite a relevant "
            f"document being found - likely a reasoning failure, not a "
            f"retrieval failure."
        )
    elif support_ratio >= 0.40 and best_contra < 0.15:
        verdict = GroundingVerdict.GROUNDED
        stage = None
        explanation = f"Answer is grounded and supported by the retrieved source (support confidence {support_ratio:.2f})."
    else:
        verdict = GroundingVerdict.LOW_CONFIDENCE
        stage = "stage_3_bad_reasoning"
        explanation = (
            f"Answer is neither clearly supported nor contradicted "
            f"(support ratio {support_ratio:.2f}, contradiction {max_contra:.2f}) "
            f"- worth a closer look."
        )

    return GroundingResult(
        verdict=verdict,
        retrieval_confidence=top_score,
        entailment_score=support_ratio,
        contradiction_score=max_contra,
        root_cause_stage=stage,
        explanation=explanation,
    )


if __name__ == "__main__":
    # Quick manual sanity checks - run this file directly to try a few cases.
    cases = [
        {
            "name": "Grounded (correct answer)",
            "answer": "You have 45 days to return a damaged item.",
            "chunks": ["Damaged or defective items may be returned within 45 days of delivery."],
            "scores": [0.6],
        },
        {
            "name": "Contradicted (wrong number - Stage 3)",
            "answer": "You have 90 days to return a damaged item.",
            "chunks": ["Damaged or defective items may be returned within 45 days of delivery."],
            "scores": [0.6],
        },
        {
            "name": "No source (Stage 1 - off topic)",
            "answer": "The capital of France is Paris.",
            "chunks": ["Standard shipping is free on orders over $50."],
            "scores": [0.05],
        },
    ]
    for case in cases:
        result = check_grounding(case["answer"], case["chunks"], case["scores"])
        print(f"\n--- {case['name']} ---")
        print("Verdict:", result.verdict.value)
        print("Root cause stage:", result.root_cause_stage)
        print("Explanation:", result.explanation)
