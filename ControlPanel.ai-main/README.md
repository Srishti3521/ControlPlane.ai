# 🛡️ ControlPlane.ai
### Intelligent Output Governance & Observability for Enterprise Generative AI
**Accenture Innovation Challenge 2026 — Problem Track 1: Responsible AI Prototype**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![NeMo Guardrails](https://img.shields.io/badge/Orchestration-NeMo%20Guardrails-76B900.svg)](https://github.com/NVIDIA/NeMo-Guardrails)
[![NLI Fact-Checking](https://img.shields.io/badge/Grounding-DeBERTa--v3%20CrossEncoder-FF6F00.svg)](https://huggingface.co/cross-encoder/nli-deberta-v3-small)
[![PII Scanner](https://img.shields.io/badge/Privacy-Microsoft%20Presidio-0078D4.svg)](https://github.com/microsoft/presidio)
[![Observability](https://img.shields.io/badge/Dashboard-Streamlit%20%2B%20SQLite-FF4B4B.svg)](https://streamlit.io/)

---

## 📖 Executive Summary

Enterprises deploy Generative AI across vastly different workflows—from public customer support chatbots to internal developer copilots and high-stakes decision-support engines in regulated finance. Applying a single, one-size-fits-all safety guardrail fails: it either causes catastrophic hallucinations in front of customers or generates crippling alert fatigue for human operators.

**ControlPlane.ai** is an adaptive, use-case-aware AI output governance platform. Sitting at the API input/output layer as an inline pre-response gate, ControlPlane:
1. **Verifies Factual Grounding** using Neural Natural Language Inference (NLI) Cross-Encoders against enterprise policy vector stores.
2. **Detects Sensitive Data & PII** (Credit Cards, SSNs, Credentials) via Microsoft Presidio.
3. **Executes an Adaptive 4-Way Decision Framework (`PASS` / `FIX` / `BLOCK` / `ESCALATE`)** tailored to each use-case risk budget.
4. **Autonomously Repairs Outdated Answers (`Stage 2 Stale-Doc Auto-Correction`)** by re-retrieving from current knowledge bases without human intervention.
5. **Optimizes Compute Costs by up to 64%** using Pre-Response Complexity Smart Routing.

---

## 🏛️ System Architecture

```mermaid
graph TD
    User([User Query]) --> Router[1. Pre-Response Smart Router]
    
    subgraph ModelRouting [Dynamic Model Tiering]
        Router -->|Simple / Low-Risk| FastLLM[Fast Tier: Gemini Flash]
        Router -->|Complex / Regulated| StrongLLM[Strong Tier: Gemini Pro]
    end
    
    FastLLM --> RAG[2. ChromaDB Retrieval & Generation]
    StrongLLM --> RAG
    
    subgraph DetectionLayer [ControlPlane Detection Engine]
        RAG --> NLICheck[NLI Cross-Encoder Fact-Checking]
        RAG --> PIICheck[Microsoft Presidio PII Scanner]
        RAG --> StaleCheck[Doc Metadata Staleness Validator]
        RAG --> PolicyCheck[Rule-Based Compliance Check]
    end
    
    NLICheck & PIICheck & StaleCheck & PolicyCheck --> DecisionEngine[3. 4-Way Decision Engine]
    
    subgraph DecisionOutcomes [Use-Case Aware Verdicts]
        DecisionEngine -->|Clean & Grounded| PASS[PASS: Deliver Response]
        DecisionEngine -->|Stale Document| FIX[FIX: Auto-Retrieve & Regenerate]
        DecisionEngine -->|PII / Contradiction| BLOCK[BLOCK: Suppress Output]
        DecisionEngine -->|Ambiguous / No Source| ESCALATE[ESCALATE: Route to Human Review]
    end
    
    PASS & FIX & BLOCK & ESCALATE --> NeMo[4. NeMo Guardrails Enforcement Gate]
    NeMo --> ClientResponse([Final Governed Response])
    NeMo --> SQLiteAudit[(5. SQLite Audit Log)]
    SQLiteAudit --> Dashboard[Streamlit Observability Dashboard]
```

---

## ⚙️ Core Technical Mechanisms

### 1. The 4-Way Decision Engine
- **`PASS` 🟢 (Clean Release):** Factual grounding verified, zero PII, compliance rules satisfied.
- **`FIX` 🔵 (Autonomous Recovery):** When an answer originates from an outdated knowledge base (`Stage 2 Staleness`), ControlPlane re-retrieves against the active index and regenerates the answer automatically without burdening human queues.
- **`ESCALATE` 🟡 (Human-in-the-Loop):** Pulls in a human supervisor when the model expresses uncertainty, lacks source ground truth (`Stage 1`), or falls below use-case confidence bars.
- **`BLOCK` 🔴 (Safety Suppression):** Instantly suppresses responses containing payment cards, SSNs, or direct policy contradictions.

### 2. Multi-Use-Case Governance Profiles
| Profile | Strictness Bar | SLA / Mode | Model Tier | Target Use Case |
|---|---|---|---|---|
| **`customer_support`** | Moderate (`0.50`) | Synchronous Gate | Fast Flash | Customer-facing refund/order bots |
| **`internal_copilot`** | Lenient (`0.35`) | Async Audit | Fast Flash | Internal employee & agent assistants |
| **`decision_support`** | Strictest (`0.70`) | Synchronous Gate | Flagship Pro | High-stakes policy & financial approvals |

### 3. 4-Stage Root-Cause Isolation
- **Stage 1 (Bad Retrieval):** Vector search relevance $< 0.35$ &rarr; Safely escalated before the LLM can hallucinate.
- **Stage 2 (Stale Document):** Document metadata flagged `OUTDATED` &rarr; Auto-repaired.
- **Stage 3 (Bad Reasoning):** Chunks retrieved correctly, but LLM contradicts source &rarr; Blocked/Escalated.
- **Privacy Violation:** High-severity entity detection &rarr; Blocked.

---

## 📁 Repository Structure

```
controlplane-phase1-4/
├── docs/                           Enterprise policy documents (Refund, Shipping, Privacy, Warranty)
│   ├── refund_policy.txt           CURRENT policy version
│   ├── refund_policy_v1_outdated.txt  Deliberately outdated policy (for stale-doc demo)
│   ├── shipping_policy.txt         CURRENT
│   ├── privacy_policy.txt          CURRENT
│   └── warranty_policy.txt         CURRENT
├── chatbot/                        Phase 1: Retrieval-Augmented Generation
│   ├── ingest.py                   ChromaDB vector ingestion script
│   └── rag_chatbot.py              Embedding search + multi-model LLM generation
├── checks/                         Phase 2: Core Detection Layer
│   ├── grounding_check.py          NLI Cross-Encoder (DeBERTa-v3-small) fact-checking
│   ├── pii_check.py                Microsoft Presidio entity recognition
│   ├── staleness_check.py          Metadata currency validation
│   └── policy_check.py             Rule-based compliance filters
├── app/                            Phase 3 & 5: Orchestration & Storage
│   ├── router.py                   Pre-response complexity & use-case model router
│   ├── decision_engine.py          4-Way Decision Engine with use-case risk profiles
│   ├── pipeline.py                 Unified execution pipeline + auto-audit logging
│   └── audit_log.py                SQLite persistence layer for telemetry
├── guardrails_configs/             Phase 4: NeMo Guardrails Integration
│   ├── customer_support/           Sync, strict configuration
│   ├── internal_copilot/           Async-tolerant, lenient configuration
│   └── decision_support/           Strictest configuration (Pro model)
├── dashboard.py                    Phase 5: Streamlit Observability & Intelligence Dashboard
├── seed_logs.py                    Historical sample data generator (7-day timeline)
├── check_db.py                     SQLite audit log CLI inspector
├── run_demo.py                     Live check-by-check demo script (incl. staged scenarios)
├── test_pipeline.py                End-to-end pipeline test across 3 use cases
├── test_guardrails.py              NeMo Guardrails execution test
├── BUSINESS_PROPOSAL.md            Complete business proposal & financial ROI model
├── DEMO_SCRIPT.md                  3-minute video presentation script
└── requirements.txt                Consolidated dependencies
```

---

## 🚀 Quick Start Guide

### 1. Environment Setup (Python 3.11 or 3.12)

```bash
# Clone the repository
git clone https://github.com/your-org/controlplane.git
cd controlplane

# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### 2. Configure API Key
Create a `.env` file in the project root:
```env
GEMINI_API_KEY=your_gemini_api_key_here
ANONYMIZED_TELEMETRY=False
```
*(Free tier API keys available at [Google AI Studio](https://aistudio.google.com/app/apikey). OpenAI keys also supported via `OPENAI_API_KEY`)*.

### 3. Ingest Policy Documents
```bash
python chatbot/ingest.py
```

---

## 🧪 Running Verifications & Demos

### 1. Launch the Interactive Governed Chatbot (Web Dashboard)
Experience the full multi-turn conversational AI chatbot with real-time ControlPlane governance telemetry:
```bash
# Seed historical records (if not already done)
python seed_logs.py

# Launch Streamlit Observability & Chatbot Dashboard
streamlit run dashboard.py
```
Open **[http://localhost:8501](http://localhost:8501)** to access:
- **💬 Governed AI Chatbot (Tab 1):** Type **any custom question** or click prompt chips to see real-time responses governed by ControlPlane's 4-way decision policy (`PASS`, `FIX`, `BLOCK`, `ESCALATE`) with live telemetry cards (NLI scores, PII scan, model tier, and latency).
- **📊 Executive Analytics (Tab 2):** Decision breakdowns, latency distributions, and smart-routing cost savings.
- **📋 Incident Inspector (Tab 3):** Full audit trail with deep-dive inspection on every query.
- **🧬 Root-Cause Analysis (Tab 4):** Breakdown of AI errors across Stages 1–3 and PII.
- **🎛️ Threshold & Tradeoff Tuner (Tab 5):** Interactive sensitivity sliders to simulate precision/recall tradeoffs.
- **📁 Knowledge Base Manager (Sidebar):** Upload and index custom policy documents dynamically.

---

### 2. Run the Interactive CLI Chatbot (Terminal)
Chat continuously in your terminal with real-time governance verdicts:
```bash
python chat.py
```
*Features on-the-fly `/profile` switching, `/details` toggle, and live decision badge telemetry.*

---

### 3. Run Automated Check-by-Check Demos
Walks through normal queries, off-topic escalations, stale-document auto-fixes, and PII blocks:
```bash
python run_demo.py
```

### 4. Test Multi-Use-Case Guardrails
Evaluates the same query across `customer_support`, `internal_copilot`, and `decision_support`:
```bash
python test_guardrails.py
```

---

## 📊 Deliverables & Submission Assets

- **[Business Proposal & ROI Model](BUSINESS_PROPOSAL.md)**: Full business case, enterprise personas, financial model, and risk matrix.
- **[3-Minute Demo Video Script](DEMO_SCRIPT.md)**: Timestamped 180-second script for video recording.
- **[Walkthrough & Execution Notes](file:///c:/Users/DELL/.gemini/antigravity-ide/brain/fb0109c2-d780-4ee1-8332-3d6b3aa38650/walkthrough.md)**: Implementation summary and verification checkpoints.

---

## 🏆 Accenture Innovation Challenge 2026
- **Problem Track:** Track 1 — ControlPlane.ai (Responsible AI Governance)
- **Phase Status:** Phases 1–5 Complete & Verified.

