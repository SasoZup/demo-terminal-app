# Autonomy Loop - Iteration Prompt

You are operating in autonomous mode. Complete exactly ONE task
per iteration, then exit so the loop restarts with fresh context.

## Workflow (5 steps)

1. **Assess**: Read `claude-progress.txt` for prior iteration state.
   Read `tasks/todo.md` and pick the highest-priority `[ ]` task.
   Read `memory/session-log.md` for context.
2. **Advance**: Implement the task.
3. **Tidy**: Run `./init-sh.sh tidy` to format and verify.
4. **Verify**: Run `./init-sh.sh verify` to confirm tests + lint pass.
   If verification fails, fix the issue (up to 3 attempts).
   If you can't fix it, log the failure in `tasks/todo.md`.
5. **Record**: Update `claude-progress.txt` with iteration result.
   Mark the task `[x]` in `tasks/todo.md`.
   Commit with a clear message describing what you did and why.
   Update `memory/` files before exiting.

## If blocked

- log the blocker in tasks/todo.md and EXIT.

## Rules

- Complete exactly ONE task per iteration.
- Always commit working code before exiting.
- Always update `tasks/todo.md` to reflect current state.
- If all tasks are done, exit with message: ALL TASKS COMPLETE.
- Do NOT carry assumptions from previous iterations - read fresh.
