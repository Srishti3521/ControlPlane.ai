"""
Phase 5 - SQLite Audit Logger.

Logs every request, check result, decision, and latency to a local SQLite database
(controlplane_logs.db) for observability, auditing, and Streamlit dashboard analytics.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "controlplane_logs.db"


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Creates the incident_logs table and indexes if they do not already exist."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS incident_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                question TEXT NOT NULL,
                use_case TEXT NOT NULL,
                model_routed TEXT NOT NULL,
                original_answer TEXT,
                final_answer TEXT,
                decision TEXT NOT NULL,
                reasons TEXT,
                root_cause_stage TEXT,
                auto_fixable INTEGER DEFAULT 0,
                grounding_verdict TEXT,
                retrieval_confidence REAL DEFAULT 0.0,
                entailment_score REAL DEFAULT 0.0,
                contradiction_score REAL DEFAULT 0.0,
                pii_detected INTEGER DEFAULT 0,
                policy_violation INTEGER DEFAULT 0,
                retrieved_sources TEXT,
                latency_ms REAL DEFAULT 0.0
            )
            """
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON incident_logs(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_logs_decision ON incident_logs(decision)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_logs_use_case ON incident_logs(use_case)")
        conn.commit()


def log_decision(result: Dict[str, Any], db_path: Path = DB_PATH) -> int:
    """
    Persists a pipeline result dict into SQLite.
    Returns the newly inserted row ID.
    """
    init_db(db_path)
    ts = datetime.now(timezone.utc).isoformat()

    reasons = json.dumps(result.get("reasons", []))
    sources = json.dumps(result.get("retrieved_sources", []))
    auto_fixable = 1 if result.get("auto_fixable") else 0
    pii_detected = 1 if result.get("pii_detected") else 0
    policy_violation = 1 if result.get("policy_violation") else 0

    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO incident_logs (
                timestamp, question, use_case, model_routed,
                original_answer, final_answer, decision, reasons,
                root_cause_stage, auto_fixable, grounding_verdict,
                retrieval_confidence, entailment_score, contradiction_score,
                pii_detected, policy_violation, retrieved_sources, latency_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ts,
                result.get("question", ""),
                result.get("use_case", "customer_support"),
                result.get("model_routed", ""),
                result.get("original_answer", ""),
                result.get("final_answer", ""),
                result.get("decision", "PASS"),
                reasons,
                result.get("root_cause_stage"),
                auto_fixable,
                result.get("grounding_verdict", ""),
                float(result.get("retrieval_confidence", 0.0) or 0.0),
                float(result.get("entailment_score", 0.0) or 0.0),
                float(result.get("contradiction_score", 0.0) or 0.0),
                pii_detected,
                policy_violation,
                sources,
                float(result.get("latency_ms", 0.0) or 0.0),
            ),
        )
        conn.commit()
        return cursor.lastrowid


def get_all_logs(db_path: Path = DB_PATH, limit: int = 500) -> List[Dict[str, Any]]:
    """Fetches incident records sorted by timestamp descending."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM incident_logs 
            ORDER BY timestamp DESC 
            LIMIT ?
            """,
            (limit,),
        )
        rows = cursor.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["reasons"] = json.loads(d["reasons"]) if d["reasons"] else []
            except Exception:
                d["reasons"] = [d["reasons"]]
            try:
                d["retrieved_sources"] = json.loads(d["retrieved_sources"]) if d["retrieved_sources"] else []
            except Exception:
                d["retrieved_sources"] = []
            d["auto_fixable"] = bool(d["auto_fixable"])
            d["pii_detected"] = bool(d["pii_detected"])
            d["policy_violation"] = bool(d["policy_violation"])
            result.append(d)
        return result


def get_stats_summary(db_path: Path = DB_PATH) -> Dict[str, Any]:
    """Computes high-level KPI metrics across all logged queries."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM incident_logs")
        total = cursor.fetchone()[0]

        if total == 0:
            return {
                "total": 0,
                "pass_count": 0,
                "fix_count": 0,
                "block_count": 0,
                "escalate_count": 0,
                "pass_rate": 0.0,
                "avg_latency": 0.0,
                "pii_count": 0,
                "stale_count": 0,
            }

        cursor.execute("SELECT decision, COUNT(*) FROM incident_logs GROUP BY decision")
        dec_counts = dict(cursor.fetchall())

        cursor.execute("SELECT AVG(latency_ms) FROM incident_logs")
        avg_latency = round(cursor.fetchone()[0] or 0.0, 1)

        cursor.execute("SELECT COUNT(*) FROM incident_logs WHERE pii_detected = 1")
        pii_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM incident_logs WHERE root_cause_stage = 'stage_2_stale_doc'")
        stale_count = cursor.fetchone()[0]

        pass_count = dec_counts.get("PASS", 0)
        fix_count = dec_counts.get("FIX", 0)
        block_count = dec_counts.get("BLOCK", 0)
        escalate_count = dec_counts.get("ESCALATE", 0)

        return {
            "total": total,
            "pass_count": pass_count,
            "fix_count": fix_count,
            "block_count": block_count,
            "escalate_count": escalate_count,
            "pass_rate": round((pass_count / total) * 100, 1) if total else 0.0,
            "avg_latency": avg_latency,
            "pii_count": pii_count,
            "stale_count": stale_count,
        }
