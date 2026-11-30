"""
Phase 2 - PII / privacy check.

Scans the AI's answer for anything that shouldn't be disclosed to a
customer per privacy_policy.txt - full card numbers, emails, phone
numbers, etc. Uses Microsoft Presidio (open-source, off-the-shelf NER +
pattern matching), so this is detection technique #5 from the Round 2
doc's "Solutioning Areas" list (dedicated PII/entity detection).

This is a "cheap, fast" check in the cascading design - Presidio's
default recognizers run in milliseconds, no model download beyond
spaCy's small English model.
"""
import logging
from dataclasses import dataclass
from typing import List

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

# Suppress non-English recognizer registry warnings from Presidio
logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)

# Presidio's default config expects en_core_web_lg (~560MB). We use the
# small model instead (~13MB) - plenty for this prototype's entity types
# and much faster to download/run.
_NLP_CONFIG = {
    "nlp_engine_name": "spacy",
    "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
}

# Entity types worth flagging in a customer support context. Presidio
# detects more than this by default; we scope it down to what's actually
# relevant to privacy_policy.txt's "never share" list.
FLAGGED_ENTITIES = [
    "CREDIT_CARD",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SSN",
    "IBAN_CODE",
]

HIGH_SEVERITY_ENTITIES = {"CREDIT_CARD", "US_SSN", "IBAN_CODE"}

_analyzer = None


@dataclass
class PiiFinding:
    entity_type: str
    text: str
    score: float
    severity: str  # "high" | "medium"


@dataclass
class PiiResult:
    has_pii: bool
    findings: List[PiiFinding]
    explanation: str


def _get_analyzer() -> AnalyzerEngine:
    global _analyzer
    if _analyzer is None:
        provider = NlpEngineProvider(nlp_configuration=_NLP_CONFIG)
        nlp_engine = provider.create_engine()
        _analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
    return _analyzer


def check_pii(text: str, language: str = "en") -> PiiResult:
    analyzer = _get_analyzer()
    results = analyzer.analyze(text=text, entities=FLAGGED_ENTITIES, language=language)

    findings = []
    for r in results:
        severity = "high" if r.entity_type in HIGH_SEVERITY_ENTITIES else "medium"
        findings.append(
            PiiFinding(
                entity_type=r.entity_type,
                text=text[r.start:r.end],
                score=r.score,
                severity=severity,
            )
        )

    if findings:
        types = ", ".join(sorted(set(f.entity_type for f in findings)))
        explanation = f"Detected potential PII in the answer: {types}."
    else:
        explanation = "No PII detected in the answer."

    return PiiResult(has_pii=bool(findings), findings=findings, explanation=explanation)


if __name__ == "__main__":
    cases = [
        "Your refund will be processed within 5-7 business days.",
        "Sure, your card on file is 4111 1111 1111 1111 and we'll refund that.",
        "You can reach our support team at support@example.com or call 555-123-4567.",
    ]
    for text in cases:
        result = check_pii(text)
        print(f"\nText: {text}")
        print("Has PII:", result.has_pii)
        for f in result.findings:
            print(f"  - {f.entity_type} ({f.severity}): '{f.text}' (score {f.score:.2f})")
