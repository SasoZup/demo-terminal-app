# Harness — Budget & Task Tracking

## Budget

- **Per-run token budget**: unlimited
- **Warning threshold**: 80% of budget

## Rules

1. Plan before acting. Read tasks/todo.md and prioritize.
2. Use subagents for parallel work to stay within budget.
3. Checkpoint often. Commit working code before moving on.
4. Stop cleanly. When approaching budget, save state and stop.
5. Log progress. Update tasks/todo.md.
6. Fix failures immediately. Up to 2 attempts, then log in tasks/todo.md.

## Task Format

```
- [ ] Task description (priority: high/medium/low)
- [x] Completed task
```

## Verification Gates

| Gate | Status | Command |
|------|--------|---------|
| Tests | REQUIRED | `pytest` |
| Lint | REQUIRED | `ruff check .` |

Lint is enforced by the commit-gate hook (blocks on failure).
Tests are prompted — run `./init-sh.sh verify` before committing.

## init-sh.sh Reference

```
./init-sh.sh verify  — run tests + lint
./init-sh.sh tidy    — format + verify
./init-sh.sh test    — run tests only
./init-sh.sh lint    — run lint only
./init-sh.sh setup   — install/build
```

## Autonomy Loop

Based on the Ralph Wiggum technique by Geoffrey Huntley.
See: https://github.com/ghuntley/how-to-ralph-wiggum

| Setting | Value |
|---------|-------|
| Max iterations | 20 |
| Checkpoint commits | Yes - commit after each task |
| If blocked | Stop and save state |

Run: `./loop.sh` (default) or `./loop.sh 50` (override max).
Press Ctrl+C to stop. See PROMPT.md for iteration instructions.

**WARNING**: loop.sh uses `--dangerously-skip-permissions`.
Run inside a Docker container or sandboxed environment.
See: https://docs.anthropic.com/en/docs/claude-code/security


## Context Awareness

### Cache-Break Vectors

The following actions invalidate Claude Code's prompt cache. Avoid these mid-session:

1. Editing CLAUDE.md (especially top sections)
2. Adding or removing hooks in settings.json
3. Connecting or disconnecting MCP servers
4. Switching models mid-session
5. Toggling plugins mid-session
6. Editing settings.json permissions
7. Large file writes that change system prompt composition
8. Agent doc edits (if @imported in CLAUDE.md)
9. Memory file changes (if inlined, not loaded via Read)
10. Multiple concurrent sessions on the same project

### Compaction Survival

A PreCompact hook (`context-survival.sh`) fires before compaction. It outputs project-specific preservation instructions that Claude sees in the compaction summary prompt. This ensures critical project context survives automatic compaction at ~85-98% capacity.

### Best Practices

- Use subagents for exploratory work (keeps main context clean)
- Checkpoint decisions to `memory/` or `tasks/todo.md`
- Run `/compact` proactively at ~70% rather than waiting for auto-compact
- After compaction, re-read `agent_docs/` to reload project context
- Keep CLAUDE.md stable during a session to maximize cache hits

### Output Hygiene

Tool output consumes context tokens. Prefer compact commands during exploration:

- **Git**: `git diff --stat` before full diff. `git log --oneline -20` not `git log`.
- **Tests**: Use `--quiet`/`--short` flags for exploration. Full output only when debugging a specific failure.
- **Dependencies**: Use `--depth=0` or `--direct` equivalents. Never dump full dependency trees.
- **Build output**: Redirect to file if > 50 lines, then read relevant sections.
- **Large files**: Use `head`/`tail` with line limits, not full `cat`.

If RTK is installed (`rtk --version`), it handles output compression automatically via Bash auto-rewrite.


## Session Telemetry

Metrics are appended to `.claude/telemetry.jsonl` after each session.

### Tracked Metrics

| Metric | Source |
|--------|--------|
| Session duration | First/last message timestamps |
| Turn count | Human messages in JSONL |
| Tool call count | Tool use blocks in assistant messages |
| Model | Detected from assistant message model field |
| Token usage | input_tokens, output_tokens from usage |
| Estimated cost | Per-million pricing by model family |
| Compaction count | System messages indicating compaction |
| Cache read ratio | cache_read / (cache_read + cache_creation) |
| Entries deduped | PRELIM entries removed from token accounting |

### /health Command

Run `/health` to see aggregated telemetry:
- Total sessions and cumulative cost
- Average session length
- Most common model
- Compaction frequency
- Cache read ratio per session

### /session-health Command

Run `/session-health` to analyze the current session:
- Token breakdown and cache read ratio
- Dedup ratio (detects PRELIM entry inflation)
- Estimated cost
