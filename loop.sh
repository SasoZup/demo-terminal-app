#!/usr/bin/env bash
# Autonomy loop - based on the Ralph Wiggum technique by Geoffrey Huntley.
# https://github.com/ghuntley/how-to-ralph-wiggum
#
# Usage: ./loop.sh [max_iterations]
#
# WARNING: This runs Claude in autonomous mode without permission prompts.
# Recommended: run inside a Docker container or sandboxed environment.
# See: https://docs.anthropic.com/en/docs/claude-code/security

set -euo pipefail

# Read config from harness-config.json if available
CONFIG_FILE=.claude/harness-config.json
if [ -f "$CONFIG_FILE" ]; then
    DEFAULT_MAX=$(grep -o '"max_iterations": *[0-9]*' "$CONFIG_FILE" | grep -o '[0-9]*' || echo 20)
    CHECKPOINT=$(grep -o '"checkpoint_commits": *[a-z]*' "$CONFIG_FILE" | grep -oE 'true|false' || echo true)
    BUDGET_TOKENS=$(grep -o '"per_run_tokens": *[0-9]*' "$CONFIG_FILE" | grep -o '[0-9]*' || echo 0)
    WARN_PERCENT=$(grep -o '"warn_at_percent": *[0-9]*' "$CONFIG_FILE" | grep -o '[0-9]*' || echo 80)
else
    DEFAULT_MAX=20
    CHECKPOINT=true
    BUDGET_TOKENS=0
    WARN_PERCENT=80
fi

MAX_ITERATIONS="${1:-$DEFAULT_MAX}"
ITERATION=0
PREV_TASK=""
STUCK_COUNT=0

# Budget tracking accumulators
CUMULATIVE_INPUT=0
CUMULATIVE_OUTPUT=0
CUMULATIVE_CACHE=0
CUMULATIVE_COST_USD=0
TOTAL_TOKENS=0
if [ "$BUDGET_TOKENS" -gt 0 ] 2>/dev/null; then
    WARN_THRESHOLD=$(( BUDGET_TOKENS * WARN_PERCENT / 100 ))
else
    BUDGET_TOKENS=0
    WARN_THRESHOLD=0
fi

# Cost summary on exit
cleanup() {
    echo ""
    echo "================================================"
    echo "  Cost Summary"
    echo "  Iterations: ${ITERATION}"
    echo "  Total tokens in: ${CUMULATIVE_INPUT}"
    echo "  Total tokens out: ${CUMULATIVE_OUTPUT}"
    echo "  Total cache tokens: ${CUMULATIVE_CACHE}"
    if [ "$CUMULATIVE_COST_USD" = "0" ] && [ "$TOTAL_TOKENS" -gt 0 ]; then
        echo "  Est. cost: unavailable (python3 required)"
    else
        echo "  Est. cost: ~\$${CUMULATIVE_COST_USD}"
    fi
    echo "================================================"
}
trap cleanup INT TERM

echo ""
echo "================================================"
echo "  AUTONOMY LOOP - STARTING"
echo "  Max iterations: ${MAX_ITERATIONS}"
echo "  Press Ctrl+C to stop at any time."
echo "================================================"
echo ""

while [ $ITERATION -lt $MAX_ITERATIONS ]; do
    ITERATION=$((ITERATION + 1))
    echo ""
    echo "--- Iteration ${ITERATION}/${MAX_ITERATIONS} ---"
    echo ""

    # Run tidy between iterations (entropy management)
    if [ $ITERATION -gt 1 ] && [ -f .claude/hooks/init-sh.sh ]; then
        bash .claude/hooks/init-sh.sh tidy 2>/dev/null || echo "Tidy failed, continuing..."
    fi

    # Feed the prompt to Claude with JSON output for cost tracking.
    # --dangerously-skip-permissions is required for unattended operation.
    RESULT_FILE=$(mktemp)
    BEFORE_HEAD=$(git rev-parse HEAD 2>/dev/null || echo "none")
    cat PROMPT.md | claude --dangerously-skip-permissions --output-format json > "$RESULT_FILE" 2>/dev/null || true

    # Parse cost from JSON result (requires python3)
    ITER_INPUT=0
    ITER_OUTPUT=0
    ITER_CACHE=0
    ITER_COST=0
    HAS_PYTHON3=false
    if command -v python3 >/dev/null 2>&1; then
        HAS_PYTHON3=true
        COST_DATA=$(python3 -c "
import json, sys
PRICING = {
    'opus': (15.0, 75.0, 18.75, 1.50),
    'sonnet': (3.0, 15.0, 3.75, 0.30),
    'haiku': (0.80, 4.0, 1.0, 0.08),
}
try:
    data = json.load(open(sys.argv[1]))
    # Try top-level usage first, then nested message.usage
    u = data.get('usage') or data.get('message', {}).get('usage', {})
    t_in = u.get('input_tokens', 0)
    t_out = u.get('output_tokens', 0)
    t_cc = u.get('cache_creation_input_tokens', 0)
    t_cr = u.get('cache_read_input_tokens', 0)
    model_id = data.get('model') or data.get('message', {}).get('model', '')
    family = 'opus' if 'opus' in model_id else 'haiku' if 'haiku' in model_id else 'sonnet'
    p_in, p_out, p_cc, p_cr = PRICING[family]
    cost = (t_in * p_in + t_out * p_out + t_cc * p_cc + t_cr * p_cr) / 1_000_000
    print(f'{t_in} {t_out} {t_cc + t_cr} {cost:.4f}')
except Exception:
    print('0 0 0 0')
" "$RESULT_FILE" 2>/dev/null) || COST_DATA="0 0 0 0"
        ITER_INPUT=$(echo "$COST_DATA" | awk '{print $1}')
        ITER_OUTPUT=$(echo "$COST_DATA" | awk '{print $2}')
        ITER_CACHE=$(echo "$COST_DATA" | awk '{print $3}')
        ITER_COST=$(echo "$COST_DATA" | awk '{print $4}')
    fi
    rm -f "$RESULT_FILE"

    # Accumulate totals (all integer arithmetic except cost)
    CUMULATIVE_INPUT=$((CUMULATIVE_INPUT + ITER_INPUT))
    CUMULATIVE_OUTPUT=$((CUMULATIVE_OUTPUT + ITER_OUTPUT))
    CUMULATIVE_CACHE=$((CUMULATIVE_CACHE + ITER_CACHE))
    TOTAL_TOKENS=$((CUMULATIVE_INPUT + CUMULATIVE_OUTPUT + CUMULATIVE_CACHE))
    if [ "$HAS_PYTHON3" = "true" ]; then
        CUMULATIVE_COST_USD=$(python3 -c "import sys; print(f'{float(sys.argv[1]) + float(sys.argv[2]):.4f}')" "$CUMULATIVE_COST_USD" "$ITER_COST" 2>/dev/null) || true
    fi

    # Budget enforcement
    if [ "$BUDGET_TOKENS" -gt 0 ] 2>/dev/null; then
        if [ "$TOTAL_TOKENS" -ge "$BUDGET_TOKENS" ]; then
            echo ""
            echo "BUDGET EXCEEDED: ${TOTAL_TOKENS} / ${BUDGET_TOKENS} tokens used."
            cleanup
            break
        fi
        if [ "$WARN_THRESHOLD" -gt 0 ] && [ "$TOTAL_TOKENS" -ge "$WARN_THRESHOLD" ]; then
            echo "WARNING: ${TOTAL_TOKENS} / ${BUDGET_TOKENS} tokens used (${WARN_PERCENT}% threshold)."
        fi
    fi

    # Detect stuck state (same first open task 2+ consecutive iterations)
    if [ -f tasks/todo.md ]; then
        CURRENT_TASK=$(grep -m1 "^- \[ \]" tasks/todo.md 2>/dev/null || echo "")
        if [ -n "$CURRENT_TASK" ] && [ "$CURRENT_TASK" = "$PREV_TASK" ]; then
            STUCK_COUNT=$((STUCK_COUNT + 1))
            if [ $STUCK_COUNT -ge 2 ]; then
                echo ""
                echo "WARNING: Same task failing ${STUCK_COUNT} consecutive iterations."
                echo "Task: ${CURRENT_TASK}"
                echo "Consider manual intervention."
            fi
        else
            STUCK_COUNT=0
        fi
        PREV_TASK="$CURRENT_TASK"
    fi

    # Checkpoint enforcement: auto-commit if Claude didn't
    if [ "$CHECKPOINT" = "true" ]; then
        AFTER_HEAD=$(git rev-parse HEAD 2>/dev/null || echo "none")
        if [ "$BEFORE_HEAD" = "$AFTER_HEAD" ]; then
            if ! git diff --quiet 2>/dev/null || ! git diff --cached --quiet 2>/dev/null; then
                git add -A && git commit -m "checkpoint: auto-commit after iteration ${ITERATION}" 2>/dev/null || true
            fi
        fi
    fi

    # Progress ledger with cost
    echo "iter=${ITERATION} | tokens_in=${ITER_INPUT} tokens_out=${ITER_OUTPUT} | cost=\$${ITER_COST} | cumulative=\$${CUMULATIVE_COST_USD}" >> claude-progress.txt

    # Check if all tasks are done.
    if [ -f tasks/todo.md ]; then
        if ! grep -q '\- \[ \]' tasks/todo.md; then
            echo ""
            echo "================================================"
            echo "  ALL TASKS COMPLETE"
            echo "  Finished after ${ITERATION} iterations."
            echo "================================================"
            cleanup
            exit 0
        fi
    fi
done

echo ""
echo "================================================"
echo "  MAX ITERATIONS REACHED (${MAX_ITERATIONS})"
echo "  Check tasks/todo.md for remaining work."
echo "================================================"
cleanup
