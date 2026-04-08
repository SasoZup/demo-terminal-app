# Task List

Track current tasks here. Claude reads this at session start.

## Format

```
- [ ] Task description (priority: high/medium/low)
- [x] Completed task
```

## Active Tasks — termgrid.py

### Phase 1: Core Framework
- [x] T1: Create `termgrid.py` with CLI argument parsing — argparse: layout (`3` or `3x2`), directory (local path or `user@host:/path`), `--dry-run` flag. Print parsed config and exit. (priority: high)
- [x] T2: Add layout parser — `"3"` → `(3,1)` vertical, `"3x2"` → `(3,2)` grid. Reject 0, negative, >10x10. (priority: high)
- [x] T3: Add target parser — detect SSH format (`user@host:/path`) vs local path. Return `(is_remote, user_host, path)`. Validate local path exists. (priority: high)

### Phase 2: Screen & Grid
- [x] T4: Add cross-platform screen size detection — `tkinter` for macOS/Linux, `ctypes.GetSystemMetrics` for Windows. Account for menu bar / taskbar offsets (~38px macOS, ~28px Linux, ~40px Windows). (priority: high)
- [x] T5: Add grid geometry calculator — given `(cols, rows, screen_w, screen_h)` return list of `(x, y, w, h)` rects with 4px gaps between tiles. Wire into `--dry-run` to print grid. (priority: high)

### Blockers
- [ ] BLOCKER: `.claude/hooks/commit-gate.sh` (line 16) and `.claude/hooks/lint.sh` (line 11) use bare `ruff` which is not on PATH — should be `python3 -m ruff check .`. Claude cannot edit these (sensitive files). User must fix manually to unblock commits. All code since T5 is staged but uncommitted. (priority: critical)

### Phase 3: Platform Launchers
- [x] T6: Add macOS launcher — AppleScript via `osascript`: `do script` + `delay 0.5` + `set bounds {x1,y1,x2,y2}`. Handle both `cd /path` and `ssh user@host -t "cd /path && $SHELL"`. (priority: high)
- [x] T7: Add Linux launcher — `gnome-terminal -- bash -c "cd ... && exec bash"` + `xdotool windowmove/windowsize` for positioning. Detect xdotool availability, handle Wayland via `GDK_BACKEND=x11`. (priority: high)
- [x] T8: Add Windows launcher — `subprocess.Popen(['powershell.exe', '-NoExit', ...], creationflags=CREATE_NEW_CONSOLE)`. Poll `EnumWindows` for HWND via ctypes. `MoveWindow` to position. Call `SetProcessDPIAware()` at startup. (priority: high)

### Phase 4: Integration & Polish
- [x] T9: Wire SSH support into all launchers — build command `ssh user@host -t "cd /path && $SHELL"`, pass to each platform launcher. Test with dry-run. (priority: medium)
- [x] T10: Error handling & polish — missing tools (xdotool, osascript), invalid paths, unsupported OS, permission errors. `--help` with usage examples. Graceful error messages. (priority: medium)
