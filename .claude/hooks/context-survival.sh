#!/usr/bin/env bash
# cc-rig hook: context-survival -- project-specific compaction survival
# Event: PreCompact
set -euo pipefail

echo "=== COMPACTION SURVIVAL INSTRUCTIONS ==="
echo ""
echo "PRESERVE the following project-critical context:"
echo ""
echo "Project: "
echo "Stack: python / fastapi"
echo "Workflow: standard"
echo ""
echo "Key commands (ALWAYS preserve):"
echo "  Test: pytest"
echo "  Lint: ruff check ."
echo "  Format: ruff format ."
echo "  Typecheck: mypy ."
echo ""
echo "Key file paths:"
echo "  Source: app/"
echo "  Tests: tests/"
echo "  Agent docs: agent_docs/"
echo ""
echo "Active features to remember:"
echo "  - Team memory: memory/ (reload decisions.md)"
echo "  - Autonomy state: claude-progress.txt"
echo "  - Budget status and token usage"
echo ""
echo "DISCARD: verbose tool output, file listings, exploration results."
echo "KEEP: decisions made, current task, blockers, branch name."
echo "=== END SURVIVAL INSTRUCTIONS ==="

exit 0
