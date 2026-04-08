#!/usr/bin/env bash
# cc-rig hook: session-context — print project context at session start
# Event: SessionStart
set -euo pipefail

echo 'Project context files:'
for f in agent_docs/architecture.md agent_docs/conventions.md agent_docs/testing.md agent_docs/deployment.md; do
  [ -f "$f" ] && echo "  $f"
done

if [ -d "memory" ]; then
  echo 'Team memory files:'
  for f in memory/decisions.md memory/session-log.md; do
    [ -f "$f" ] && echo "  $f"
  done
fi

exit 0
