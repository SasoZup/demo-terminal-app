#!/usr/bin/env bash
# cc-rig hook: commit-gate — lint gate + test reminder before commit
# Event: PreToolUse (Bash)
# Exit 2 = block the tool use
set -euo pipefail

# Read the tool input from stdin
INPUT=$(cat 2>/dev/null || echo "")

# Only fire on git commit commands
if ! echo "$INPUT" | grep -q "git commit"; then
  exit 0
fi

# Always run lint — block (exit 2) on failure
if ! ruff check .; then
  echo "Commit gate: lint failed. Fix lint errors before committing." >&2
  exit 2
fi

# Lint passed — prompt about tests
echo "Commit gate: lint passed. Did you run tests? If not, run ./init-sh.sh verify first." >&2

exit 0
