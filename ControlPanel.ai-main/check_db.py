from app.audit_log import get_all_logs, get_stats_summary

logs = get_all_logs(limit=5)
print(f"Total logs fetched (showing 5): {len(logs)}\n")
for log in logs:
    print(f"[{log['decision']}] {log['use_case']} — {log['question'][:50]}")

print("\n--- Summary Stats ---")
print(get_stats_summary())