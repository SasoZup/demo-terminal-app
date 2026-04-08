# Session Log (git-tracked, shared)

Brief log of what was done each session. Keep only the last 20 entries.
Older entries should be summarized into a single "history" line.

Format: `[YYYY-MM-DD] <one-line summary of session>`

<!-- Entries below -->
[2026-04-08] Iter 2: Added parse_layout() to termgrid.py — "3"→(3,1), "3x2"→(3,2), rejects invalid. Marked T1+T2 done, 21 tests passing.
[2026-04-08] Iter 3: Added parse_target() — detects SSH (user@host:/path) vs local path, validates local exists, expands ~. Integrated into main(). T3 done, 31 tests passing.
[2026-04-08] Iter 4: Added get_screen_size() — tkinter for macOS/Linux, ctypes for Windows, per-platform taskbar offsets. Wired into main() config + dry-run output. T4 done, 39 tests passing.
[2026-04-08] Iter 5: Added calculate_grid() — returns (x,y,w,h) rects with 4px gaps, row-major order. Wired into main() dry-run with tile positions. T5 done, 47 tests passing.
[2026-04-08] Iter 6: Added launch_macos() — AppleScript via osascript, positions Terminal.app windows with bounds. _build_cd_command() for local/SSH. main() dispatches on Darwin. T6 done, 58 tests passing. Commit blocked by hook (ruff not on PATH).
[2026-04-08] Iter 7: Added launch_linux() — gnome-terminal + xdotool, GDK_BACKEND=x11 for Wayland, tool availability checks. main() dispatches on Linux. T7 done, 68 tests passing.
[2026-04-08] Iter 8: Added launch_windows() — PowerShell + ctypes EnumWindows/MoveWindow, DPI-aware, unique window titles for HWND lookup. main() dispatches on Windows. T8 done, 76 tests passing.
[2026-04-08] Iter 9: T9 SSH support — already wired via _build_cd_command() in T6-T8. Enhanced dry-run to display resolved command (cd or ssh). T9 done, 77 tests passing.
[2026-04-08] Iter 10: T10 error handling & polish — osascript/powershell.exe availability checks, RuntimeError/PermissionError/CalledProcessError catch in main(). All T1-T10 complete, 81 tests passing.
