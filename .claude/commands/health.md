---
description: Show session telemetry and project health metrics
allowed-tools: Bash, Read
---

Read `.claude/telemetry.jsonl` and display aggregated metrics:

1. Total sessions recorded
2. Total estimated cost (sum of estimated_cost_usd)
3. Average session duration (minutes)
4. Average turns per session
5. Most common model used
6. Total compactions across all sessions
7. Last 5 session summaries (date, duration, cost, compactions)
8. Cache read ratio per session (from cache_read_ratio field)
9. Dedup activity (sessions where entries_deduped > 0)

Format as a clear summary table. If the file does not exist or is empty,
report "No telemetry data yet. Complete a session to start collecting metrics."
