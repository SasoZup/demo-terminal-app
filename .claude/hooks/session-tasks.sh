#!/usr/bin/env bash
# cc-rig hook: session-tasks — print task summary at session start
# Event: SessionStart
set -euo pipefail

# Count open and done tasks from tasks/todo.md
if [ -f "tasks/todo.md" ]; then
  OPEN=$(grep -c "^- \[ \]" tasks/todo.md 2>/dev/null || echo 0)
  DONE=$(grep -c "^- \[x\]" tasks/todo.md 2>/dev/null || echo 0)
  echo "Tasks: ${OPEN} open, ${DONE} done" >&2
  if [ -d "memory" ]; then
    MLINES=$(cat memory/*.md 2>/dev/null | wc -l || echo 0)
    echo "Memory: ${MLINES} lines" >&2
  fi
else
  echo "No tasks/todo.md found." >&2
fi

exit 0
