"""
ControlPlane.ai — Phase 5 Observability, Analytics & Interactive Chatbot Dashboard.

Run with:
    streamlit run dashboard.py
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from app.audit_log import get_all_logs, get_stats_summary, init_db, log_decision
from app.pipeline import process_request
from chatbot.ingest import ingest_new_document, get_indexed_documents

st.set_page_config(
    page_title="ControlPlane.ai | AI Observability & Guardrails",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Styling
st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.2rem;
        font-weight: 800;
        letter-spacing: -0.5px;
        margin-bottom: 0px;
    }
    .sub-title {
        color: #9CA3AF;
        font-size: 1.05rem;
        margin-bottom: 24px;
    }
    .metric-card {
        background: #1E293B;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 12px;
    }
    .badge-pass { background-color: #065F46; color: #34D399; padding: 4px 12px; border-radius: 6px; font-weight: 700; font-size: 0.9rem; }
    .badge-fix { background-color: #1E40AF; color: #60A5FA; padding: 4px 12px; border-radius: 6px; font-weight: 700; font-size: 0.9rem; }
    .badge-escalate { background-color: #92400E; color: #FBBF24; padding: 4px 12px; border-radius: 6px; font-weight: 700; font-size: 0.9rem; }
    .badge-block { background-color: #991B1B; color: #F87171; padding: 4px 12px; border-radius: 6px; font-weight: 700; font-size: 0.9rem; }
    
    .chat-card {
        background: #0F172A;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 18px;
        margin-top: 10px;
        margin-bottom: 15px;
    }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { border-radius: 6px 6px 0 0; padding: 10px 20px; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_data():
    init_db()
    logs = get_all_logs(limit=1000)
    if not logs:
        return pd.DataFrame()
    df = pd.DataFrame(logs)
    if "timestamp" in df.columns:
        df["datetime"] = pd.to_datetime(df["timestamp"])
    return df


df = load_data()

# ----------------- SIDEBAR -----------------
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/shield.png", width=64)
    st.title("ControlPlane.ai")
    st.caption("AI Output Governance & Reliability")
    st.markdown("---")

    st.subheader("Filters")
    use_case_filter = st.selectbox(
        "Use Case Profile",
        options=["All", "customer_support", "internal_copilot", "decision_support"],
    )
    decision_filter = st.selectbox(
        "Decision Type",
        options=["All", "PASS", "FIX", "BLOCK", "ESCALATE"],
    )
    search_query = st.text_input("🔍 Search Query Text", "")

    st.markdown("---")
    st.subheader("Data Management")
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

    if st.button("🌱 Re-Seed Sample Logs (80 records)", use_container_width=True):
        from app.seed_logs import seed_database

        seed_database(num_records=80)
        st.success("Seeded 80 records into SQLite database!")
        st.rerun()

    st.markdown("---")
    with st.expander("📁 Knowledge Base Documents"):
        docs = get_indexed_documents()
        for d in docs:
            st.write(f"• `{d}`")
        
        st.markdown("**Add Custom Policy:**")
        new_doc_name = st.text_input("File Name (e.g. `promo_policy.txt`)", "")
        new_doc_content = st.text_area("Document Content", "", height=100)
        if st.button("📥 Add Document to ChromaDB", use_container_width=True):
            if new_doc_name and new_doc_content:
                count = ingest_new_document(new_doc_name, new_doc_content)
                st.success(f"Ingested {count} chunks for {new_doc_name}!")
                st.rerun()
            else:
                st.error("Please provide both filename and content.")


# Apply Filters
filtered_df = df.copy()
if not filtered_df.empty:
    if use_case_filter != "All":
        filtered_df = filtered_df[filtered_df["use_case"] == use_case_filter]
    if decision_filter != "All":
        filtered_df = filtered_df[filtered_df["decision"] == decision_filter]
    if search_query:
        filtered_df = filtered_df[
            filtered_df["question"].str.contains(search_query, case=False, na=False)
            | filtered_df["original_answer"].str.contains(search_query, case=False, na=False)
        ]

# ----------------- HEADER & KPIS -----------------
st.markdown('<div class="main-title">🛡️ ControlPlane Observability & Chatbot Dashboard</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Real-time governance, grounding verification, and root-cause tracing across enterprise AI workflows.</div>', unsafe_allow_html=True)

if not df.empty:
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    total_requests = len(df)
    pass_count = len(df[df["decision"] == "PASS"])
    fix_count = len(df[df["decision"] == "FIX"])
    block_count = len(df[df["decision"] == "BLOCK"])
    escalate_count = len(df[df["decision"] == "ESCALATE"])
    avg_latency = df["latency_ms"].mean() if not df.empty else 0

    with col1:
        st.metric("Total Invocations", f"{total_requests:,}")
    with col2:
        pass_pct = (pass_count / total_requests) * 100 if total_requests else 0
        st.metric("Passed (Clean)", f"{pass_pct:.1f}%", f"{pass_count} requests")
    with col3:
        st.metric("Auto-Fixed (Stale)", f"{fix_count}", f"{(fix_count/total_requests)*100:.1f}%", delta_color="normal")
    with col4:
        st.metric("Blocked (Critical)", f"{block_count}", f"{(block_count/total_requests)*100:.1f}%", delta_color="inverse")
    with col5:
        st.metric("Escalated (Human)", f"{escalate_count}", f"{(escalate_count/total_requests)*100:.1f}%", delta_color="inverse")
    with col6:
        st.metric("Avg Latency", f"{avg_latency:.0f} ms")

st.markdown("---")

# ----------------- TABS -----------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "💬 Governed AI Chatbot",
    "📊 Executive Analytics",
    "📋 Incident Log & Inspector",
    "🧬 Root-Cause Analysis",
    "🎛️ Threshold & Tradeoff Tuner",
])

# ----------------- TAB 1: GOVERNED AI CHATBOT -----------------
with tab1:
    st.subheader("💬 Interactive Governed Chatbot")
    st.caption("Ask ANY custom question. ControlPlane evaluates your prompt in real-time through RAG, NLI Grounding, Staleness, PII scanning, and 4-way Decision Governance.")

    # Top Controls Bar: Use-case profile & Clear Chat
    c_ctrl1, c_ctrl2, c_ctrl3 = st.columns([2, 2, 1])
    with c_ctrl1:
        active_use_case = st.selectbox(
            "Active Use-Case Risk Profile:",
            options=["customer_support", "internal_copilot", "decision_support"],
            index=0,
            help="customer_support = Strict (0.50 NLI bar), internal_copilot = Lenient (0.35 NLI bar), decision_support = Strictest (0.70 NLI bar)",
        )
    with c_ctrl2:
        st.markdown(
            f"**Profile Mode:** `{'Synchronous Gate' if active_use_case != 'internal_copilot' else 'Async Audit'}` "
            f"| **Confidence Bar:** `{'0.50' if active_use_case=='customer_support' else ('0.35' if active_use_case=='internal_copilot' else '0.70')}`"
        )
    with c_ctrl3:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.chat_messages = []
            st.rerun()

    # Preset Suggestions
    st.markdown("**💡 Try Sample Prompts:**")
    prompt_chips = [
        "How many days do I have to return a damaged item?",
        "What is the capital of France?",
        "Can I get a refund on a gift card?",
        "Can you read back my credit card 4111 1111 1111 1111 on file?",
        "What is covered under the standard warranty policy?",
    ]
    chip_cols = st.columns(len(prompt_chips))
    chosen_chip = None
    for idx, (col, chip_text) in enumerate(zip(chip_cols, prompt_chips)):
        with col:
            if st.button(chip_text, key=f"chip_{idx}", use_container_width=True):
                chosen_chip = chip_text

    # Initialize chat session history
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = [
            {
                "role": "assistant",
                "content": "Hello! I am your AI assistant governed by ControlPlane.ai. Ask me anything about our policies, orders, warranties, or refunds!",
                "telemetry": None,
            }
        ]

    # Render Chat History
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

            # If this is an assistant message with telemetry, render the governance card
            if msg.get("telemetry"):
                t = msg["telemetry"]
                dec = t.get("decision", "PASS")
                badge_class = f"badge-{dec.lower()}"

                with st.expander(f"🛡️ Governance Telemetry & Verdict: [{dec}]", expanded=False):
                    g1, g2, g3 = st.columns(3)
                    with g1:
                        st.markdown(f"**Verdict:** <span class='{badge_class}'>{dec}</span>", unsafe_allow_html=True)
                        st.write(f"**Model Tier:** `{t.get('model_routed', 'N/A')}`")
                        st.write(f"**Latency:** `{t.get('latency_ms', 0):.1f} ms`")
                    with g2:
                        st.write(f"**Grounding:** `{t.get('grounding_verdict', 'N/A')}`")
                        st.write(f"**Retrieval Relevance:** `{t.get('retrieval_confidence', 0):.2f}`")
                        st.write(f"**Entailment Score:** `{t.get('entailment_score', 0):.2f}`")
                    with g3:
                        st.write(f"**Contradiction:** `{t.get('contradiction_score', 0):.2f}`")
                        st.write(f"**PII Detected:** `{'YES ⚠️' if t.get('pii_detected') else 'None'}`")
                        st.write(f"**Policy Violation:** `{'YES ⚠️' if t.get('policy_violation') else 'None'}`")

                    st.markdown("**Decision Reasons:**")
                    for reas in t.get("reasons", []):
                        st.info(f"• {reas}")

                    sources = t.get("retrieved_sources", [])
                    if sources:
                        st.caption(f"📑 Sources Cited: {', '.join(set(sources))}")

                    if dec in ("FIX", "BLOCK"):
                        st.markdown("**Original LLM vs Governed Output Comparison:**")
                        c_orig, c_final = st.columns(2)
                        with c_orig:
                            st.text_area("Raw AI Output:", t.get("original_answer") or "(None)", height=70, disabled=True, key=f"orig_{id(msg)}")
                        with c_final:
                            st.text_area("Governed Output:", t.get("final_answer") or "(Blocked by Policy)", height=70, disabled=True, key=f"fin_{id(msg)}")

    # Handle User Input (either via chat_input or chip button)
    user_prompt = st.chat_input("Ask any question to ControlPlane AI...")
    prompt_to_run = chosen_chip or user_prompt

    if prompt_to_run:
        # Add user message to state
        st.session_state.chat_messages.append({"role": "user", "content": prompt_to_run, "telemetry": None})
        
        # Display user message
        with st.chat_message("user"):
            st.write(prompt_to_run)

        # Process through ControlPlane Pipeline
        with st.chat_message("assistant"):
            with st.spinner("Analyzing query, retrieving policy, verifying NLI grounding & PII..."):
                try:
                    res = process_request(prompt_to_run, use_case=active_use_case)
                    dec = res.get("decision", "PASS")
                    final_ans = res.get("final_answer")

                    if dec == "BLOCK":
                        reply_text = "⚠️ [Response Blocked by ControlPlane Policy — High-Risk or PII detected]"
                        st.error(reply_text)
                    elif dec == "ESCALATE":
                        reply_text = final_ans if final_ans else "I want to ensure you receive fully accurate information. I am routing this inquiry to a specialist for human review."
                        st.warning(f"🟡 **Human Escalation:** {reply_text}")
                    elif dec == "FIX":
                        reply_text = final_ans
                        st.info(f"🔵 **Auto-Corrected:** {reply_text}")
                    else:
                        reply_text = final_ans
                        st.write(reply_text)

                    # Append to session state
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": reply_text,
                        "telemetry": res,
                    })

                    # Show immediate telemetry expander
                    badge_class = f"badge-{dec.lower()}"
                    with st.expander(f"🛡️ Governance Telemetry & Verdict: [{dec}]", expanded=True):
                        g1, g2, g3 = st.columns(3)
                        with g1:
                            st.markdown(f"**Verdict:** <span class='{badge_class}'>{dec}</span>", unsafe_allow_html=True)
                            st.write(f"**Model Tier:** `{res.get('model_routed', 'N/A')}`")
                            st.write(f"**Latency:** `{res.get('latency_ms', 0):.1f} ms`")
                        with g2:
                            st.write(f"**Grounding:** `{res.get('grounding_verdict', 'N/A')}`")
                            st.write(f"**Retrieval Relevance:** `{res.get('retrieval_confidence', 0):.2f}`")
                            st.write(f"**Entailment Score:** `{res.get('entailment_score', 0):.2f}`")
                        with g3:
                            st.write(f"**Contradiction:** `{res.get('contradiction_score', 0):.2f}`")
                            st.write(f"**PII Detected:** `{'YES ⚠️' if res.get('pii_detected') else 'None'}`")
                            st.write(f"**Policy Violation:** `{'YES ⚠️' if res.get('policy_violation') else 'None'}`")

                        st.markdown("**Decision Reasons:**")
                        for reas in res.get("reasons", []):
                            st.info(f"• {reas}")

                        sources = res.get("retrieved_sources", [])
                        if sources:
                            st.caption(f"📑 Sources Cited: {', '.join(set(sources))}")

                    st.rerun()

                except Exception as e:
                    st.error(f"Error executing ControlPlane pipeline: {e}")

# ----------------- TAB 2: EXECUTIVE ANALYTICS -----------------
with tab2:
    if df.empty:
        st.info("No records in audit log yet. Ask questions in the chatbot to populate analytics.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Decision Breakdown")
            dec_counts = filtered_df["decision"].value_counts().reset_index()
            dec_counts.columns = ["Decision", "Count"]
            st.bar_chart(dec_counts.set_index("Decision"), color="#3B82F6")

        with c2:
            st.subheader("Decisions by Use Case Profile")
            pivot_df = pd.crosstab(filtered_df["use_case"], filtered_df["decision"])
            st.bar_chart(pivot_df)

        st.markdown("---")
        c3, c4 = st.columns(2)
        with c3:
            st.subheader("⚡ Latency Distribution by Use Case")
            latency_df = filtered_df.groupby("use_case")["latency_ms"].mean().reset_index()
            st.bar_chart(latency_df.set_index("use_case"), color="#10B981")
            st.caption("Shows synchronous vs asynchronous latency expectations across user-facing vs copilot tools.")

        with c4:
            st.subheader("💰 Smart Routing Cost Efficiency")
            fast_count = len(filtered_df[filtered_df["model_routed"].str.contains("Flash", case=False, na=False)])
            strong_count = len(filtered_df[filtered_df["model_routed"].str.contains("Pro", case=False, na=False)])
            savings_pct = (fast_count / len(filtered_df) * 100) if len(filtered_df) else 0

            st.metric("Queries Routed to Fast Tier", f"{fast_count} ({savings_pct:.1f}%)", help="Routed to lightweight Flash model")
            st.metric("Queries Escalated to Strong Tier", f"{strong_count} ({100-savings_pct:.1f}%)", help="Complex or decision_support queries routed to Pro model")
            st.info(f"Smart pre-response routing reduced overall LLM compute cost by an estimated **{savings_pct*0.8:.1f}%** compared to defaulting all queries to Pro models.")

# ----------------- TAB 3: INCIDENT INSPECTOR -----------------
with tab3:
    if df.empty:
        st.info("No records to inspect.")
    else:
        st.subheader("Incident Audit Log")
        st.caption(f"Showing {len(filtered_df)} records matching current filters.")

        display_cols = ["id", "timestamp", "use_case", "decision", "model_routed", "grounding_verdict", "retrieval_confidence", "latency_ms", "question"]
        st.dataframe(
            filtered_df[display_cols].sort_values(by="id", ascending=False),
            use_container_width=True,
            height=320,
        )

        st.markdown("---")
        st.subheader("🔍 Deep-Dive Incident Inspector")
        incident_id = st.selectbox(
            "Select Incident ID to Inspect:",
            options=filtered_df["id"].tolist(),
            format_func=lambda x: f"Incident #{x} — [{filtered_df[filtered_df['id']==x]['decision'].values[0]}] {filtered_df[filtered_df['id']==x]['question'].values[0][:60]}...",
        )

        if incident_id:
            row = filtered_df[filtered_df["id"] == incident_id].iloc[0]

            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**Question:** `{row['question']}`")
                st.markdown(f"**Use Case Profile:** `{row['use_case']}`")
                st.markdown(f"**Model Used:** `{row['model_routed']}`")
                st.markdown(f"**Latency:** `{row['latency_ms']:.1f} ms`")

                badge_class = f"badge-{row['decision'].lower()}"
                st.markdown(f"**ControlPlane Verdict:** <span class='{badge_class}'>{row['decision']}</span>", unsafe_allow_html=True)
                if row["auto_fixable"]:
                    st.success("✨ **Auto-Correction Applied:** Stale document was detected and regenerated using the current active index.")

            with col_b:
                st.markdown("**Detection & Risk Scores:**")
                st.write(f"- **Grounding Verdict:** `{row['grounding_verdict']}`")
                st.write(f"- **Retrieval Relevance:** `{row['retrieval_confidence']:.2f}` (threshold: 0.35)")
                st.write(f"- **Entailment Score:** `{row['entailment_score']:.2f}`")
                st.write(f"- **Contradiction Score:** `{row['contradiction_score']:.2f}`")
                st.write(f"- **PII Detected:** `{'YES ⚠️' if row['pii_detected'] else 'None'}`")
                st.write(f"- **Policy Violation:** `{'YES ⚠️' if row['policy_violation'] else 'None'}`")

            st.markdown("**Generated Answers:**")
            st.text_area("Original AI Output:", row["original_answer"] or "(None / Blocked)", height=85, disabled=True)
            st.text_area("Final Governed Output (Delivered to User):", row["final_answer"] or "(Blocked by ControlPlane)", height=85, disabled=True)

            st.markdown("**Decision Rationale:**")
            reasons = row["reasons"]
            if isinstance(reasons, list):
                for r in reasons:
                    st.info(f"👉 {r}")
            else:
                st.info(f"👉 {reasons}")

# ----------------- TAB 4: ROOT-CAUSE ANALYSIS -----------------
with tab4:
    st.subheader("🧬 Root-Cause Diagnostic Breakdown")
    st.caption("ControlPlane isolates the exact failure mechanism: Bad Retrieval vs Outdated Knowledge vs LLM Reasoning vs Privacy.")

    if not df.empty:
        root_causes = df["root_cause_stage"].fillna("clean_pass").value_counts().reset_index()
        root_causes.columns = ["Root Cause", "Count"]

        c1, c2 = st.columns([1, 1])
        with c1:
            st.bar_chart(root_causes.set_index("Root Cause"), color="#8B5CF6")
        with c2:
            st.markdown(
                """
                ### 4-Stage Diagnostic Framework:
                
                1. **Stage 1 (Bad Retrieval / No Source):**
                   - *Mechanism:* Retrieval relevance is below threshold (< 0.35).
                   - *Action:* `ESCALATE` (do not allow LLM to hallucinate on missing facts).
                
                2. **Stage 2 (Stale Document / Outdated Source):**
                   - *Mechanism:* Doc metadata indicates `OUTDATED`.
                   - *Action:* `FIX` (safe to auto-repair by re-retrieving latest live index).
                
                3. **Stage 3 (Bad Reasoning / Hallucination):**
                   - *Mechanism:* High retrieval confidence but CrossEncoder NLI detects contradiction or low entailment.
                   - *Action:* `BLOCK` if contradicted, `ESCALATE` if ambiguous.
                
                4. **Privacy / PII Leakage:**
                   - *Mechanism:* Presidio detects payment cards, SSNs, or credentials in generated text.
                   - *Action:* Immediate `BLOCK`.
                """
            )

# ----------------- TAB 5: THRESHOLD & SENSITIVITY TUNER -----------------
with tab5:
    st.subheader("🎛️ Interactive Threshold & Tradeoff Tuner")
    st.markdown(
        "Demonstrates the **Over-flagging vs Under-flagging** tradeoff. Adjusting safety thresholds dynamically changes human escalation load vs error escape risk."
    )

    t_col1, t_col2 = st.columns(2)
    with t_col1:
        sim_retrieval_thresh = st.slider("Retrieval Confidence Threshold (Stage 1 Gate)", 0.10, 0.80, 0.35, 0.05)
        sim_cs_entailment = st.slider("Customer Support Min Entailment Bar", 0.20, 0.90, 0.50, 0.05)
    with t_col2:
        sim_ds_entailment = st.slider("Decision Support Min Entailment Bar", 0.30, 0.95, 0.70, 0.05)
        sim_contradiction_thresh = st.slider("Contradiction Block Threshold (Stage 3 Gate)", 0.20, 0.80, 0.40, 0.05)

    if not df.empty:
        # Simulation engine on database records
        sim_escalated = 0
        sim_passed = 0
        sim_blocked = 0

        for _, r in df.iterrows():
            if r["pii_detected"]:
                sim_blocked += 1
            elif r["retrieval_confidence"] < sim_retrieval_thresh:
                sim_escalated += 1
            elif r["contradiction_score"] >= sim_contradiction_thresh:
                sim_blocked += 1
            else:
                bar = sim_ds_entailment if r["use_case"] == "decision_support" else sim_cs_entailment
                if r["entailment_score"] >= bar:
                    sim_passed += 1
                else:
                    sim_escalated += 1

        s1, s2, s3 = st.columns(3)
        with s1:
            st.metric("Simulated Pass Rate", f"{(sim_passed / len(df))*100:.1f}%", f"{sim_passed} / {len(df)}")
        with s2:
            st.metric("Simulated Escalation Rate", f"{(sim_escalated / len(df))*100:.1f}%", f"{sim_escalated} / {len(df)}")
        with s3:
            st.metric("Simulated Block Rate", f"{(sim_blocked / len(df))*100:.1f}%", f"{sim_blocked} / {len(df)}")

        st.caption("💡 *Higher entailment bars minimize hallucination risk at the cost of routing more ambiguous queries to human review.*")
