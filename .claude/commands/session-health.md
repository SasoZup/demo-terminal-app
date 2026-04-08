---
description: Analyze current session for token accounting and cache health
allowed-tools: Bash, Read
---

Find the most recent JSONL session file for this project in
~/.claude/projects/ and analyze it:

1. Total assistant entries (raw count)
2. Entries after dedup (consecutive entries with identical
   cache_creation and cache_read token pairs, keep last only)
3. Dedup ratio (raw / deduped, 1.0 = no duplicates)
4. Token breakdown: input, output, cache_creation, cache_read
5. Cache read ratio: cache_read / (cache_read + cache_creation)
6. Estimated cost using per-million pricing:
   - Opus: ($15, $75, $18.75, $1.50)
   - Sonnet: ($3, $15, $3.75, $0.30)
   - Haiku: ($0.80, $4, $1.0, $0.08)
7. Turn count and tool call count

Display as a clear summary with raw numbers.
