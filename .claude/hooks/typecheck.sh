#!/usr/bin/env bash
# cc-rig hook: typecheck — typecheck before git commit
# Event: PreToolUse (Bash matching git commit)
set -euo pipefail

# Read the tool input from stdin
INPUT=$(cat 2>/dev/null || echo "")

# Only run on git commit commands
if echo "$INPUT" | grep -q "git commit"; then
  mypy .
  exit $?
fi

exit 0
