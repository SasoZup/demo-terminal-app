#!/usr/bin/env bash
# cc-rig hook: stop-validator — check work before stopping
# Event: Stop
set -euo pipefail

# Check for uncommitted changes
if git diff --quiet 2>/dev/null && git diff --cached --quiet 2>/dev/null; then
  echo "All changes committed."
else
  echo "WARNING: There are uncommitted changes."
fi

# Remind about tests — don't run the full suite on every stop
echo "Reminder: run \"pytest\" before committing if you have not already."

exit 0
