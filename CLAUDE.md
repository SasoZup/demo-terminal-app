# my-project

A fastapi project

- **Stack**: python / fastapi
- **Type**: api
- **Source**: `app/`  **Tests**: `tests/`

## Commands

- **Test**: `pytest`
- **Lint**: `ruff check .`
- **Format**: `ruff format .`
- **Typecheck**: `mypy .`

## Guardrails

- Run tests before committing. Run lint before pushing.
- Never commit .env, credentials, or secrets.
- Never push directly to main/master.
- Never run destructive commands (rm -rf /, DROP TABLE).
- Prefer editing existing files over creating new ones.
- Keep commits small and focused. One concern per commit.
- Never edit CLAUDE.md during a session. Use CLAUDE.local.md for notes.
- Never toggle hooks, MCP servers, or plugins mid-session.
- Never switch models mid-conversation. Use subagents for model escalation.
- Load memory via Read tool at runtime. Never paste memory into CLAUDE.md.
- Use `pytest -q --tb=short` for exploration. Full output only when debugging a failure.
- Use `git diff --stat` before full diff on large changesets.
- Budget-aware: plan before acting, checkpoint often, stop cleanly at budget warning.
- Commits are gate-checked: lint must pass. Run ./init-sh.sh verify before committing.
- Autonomy mode active. Follow PROMPT.md for iteration instructions.
- Context-aware: checkpoint decisions to memory before compaction.

## Compaction Survival

When context is compacted, preserve these project essentials:

### Always Preserve
- Project:  (python/fastapi)
- Commands: test=`pytest`, lint=`ruff check .`, format=`ruff format .`
- Source: `app/`, Tests: `tests/`
- Current task, branch name, and decisions made this session
- Team memory location: `memory/` (reload `decisions.md` after compaction)
- Autonomy iteration number and progress from `claude-progress.txt`
- Budget status and token usage so far

### Always Discard
- Verbose tool output, file listings, and exploration results
- Resolved discussions and completed sub-tasks
- Full file contents (re-read after compaction if needed)

### Custom /compact
When using `/compact`, include: "Preserve  project context: python/fastapi, commands, current task, and key decisions."

## Workflow Principles

- **Plan first.** Before writing any code, describe your approach and wait for approval. Use `/plan` or `/assumptions` before implementing non-trivial changes.
- **Clarify before coding.** If the requirements are ambiguous, ask clarifying questions before writing any code.
- **Research before coding.** Spawn an explorer subagent (Task tool with Explore type) to map unfamiliar code before modifying it. Keep the main context clean.
- **Suggest tests.** After writing code, list the edge cases and suggest test cases to cover them.
- **Break up large changes.** If a task requires changes to more than 3 files, stop and break it into smaller tasks first.
- **Test-first debugging.** When there's a bug, start by writing a test that reproduces it, then fix it until the test passes.
- **Verify before done.** Run tests, lint, and typecheck before committing. Never assume code works without running it.
- **Fix failures immediately.** When tests or lint fail, diagnose and fix the root cause now. Don't log it for later.
- **Learn from corrections.** Every time you are corrected, reflect on what went wrong and plan to avoid the same mistake again.
- **Demand elegance.** After getting code working, consider a refactor pass. Leave code measurably better than you found it.
- **Save learnings.** Auto-memory handles personal continuity. Use `/remember` for team knowledge — decisions, patterns, and gotchas.

## Framework Rules (FastAPI)
- All route handlers must be `async def`. Use sync `def` only for pure CPU-bound work with no I/O.
- Request/response models use Pydantic v2 `BaseModel`. Never pass raw dicts across API boundaries.
- Use `Depends()` for dependency injection — database sessions, auth, config, and shared services.
- Raise `HTTPException` (or custom subclasses) for error responses. Never return bare dicts with status codes.
- Path operations go in routers (`APIRouter`), not directly on the `app`.
- Background tasks use `BackgroundTasks` parameter or Celery/ARQ for long-running work. Never block the event loop.
- Always set `response_model` on endpoints to control serialization and auto-generate OpenAPI schemas.

## Agent Docs

Read @agent_docs/architecture.md @agent_docs/conventions.md for core context.
Additional docs: @agent_docs/testing.md @agent_docs/deployment.md
@agent_docs/cache-friendly-workflow.md

## Installed Skills

Community skills auto-installed by cc-rig:

- **Coding**: modern-python (trailofbits/skills)
  - ecc-python-patterns (affaan-m/everything-claude-code)
- **Testing**: property-based-testing (trailofbits/skills)
  - webapp-testing (anthropics/skills)
  - ecc-python-testing (affaan-m/everything-claude-code)
- **Review**: requesting-code-review (obra/superpowers)
  - receiving-code-review (obra/superpowers)
  - desloppify (peteromallet/desloppify)
- **Security**: owasp-security (agamm/claude-code-owasp)
  - insecure-defaults (trailofbits/skills)
- **Database**: supabase-postgres-best-practices (supabase/agent-skills)
  - planetscale-postgresql (planetscale/database-skills)
- **Devops**: github-actions-generator (akin-ozer/cc-devops-skills)
  - dockerfile-generator (akin-ozer/cc-devops-skills)
  - finishing-a-development-branch (obra/superpowers)

Manage: `cc-rig skills list` | Browse: [skills.sh](https://skills.sh/)

## Memory

Two memory systems work together:
- **Auto-memory** (`~/.claude/projects/`): Personal notes, loaded automatically each session.
- **Team memory** (`memory/`): Git-tracked shared knowledge for the whole team.

Team memory files — load via Read tool when context is needed:
- `memory/decisions.md` — architectural decisions
- `memory/patterns.md` — discovered patterns
- `memory/gotchas.md` — known issues and surprises
- `memory/people.md` — team ownership
- `memory/session-log.md` — brief session history
- See `memory/MEMORY-README.md` for usage instructions.

## Current Context

_This section is updated each session. Everything above is static._

- **Current task**: (none)
- **Branch**: main
