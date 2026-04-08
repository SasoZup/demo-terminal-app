# Session Log (git-tracked, shared)

Brief log of what was done each session. Keep only the last 20 entries.
Older entries should be summarized into a single "history" line.

Format: `[YYYY-MM-DD] <one-line summary of session>`

<!-- Entries below -->
[2026-04-08] Iter 2: Added parse_layout() to termgrid.py — "3"→(3,1), "3x2"→(3,2), rejects invalid. Marked T1+T2 done, 21 tests passing.
[2026-04-08] Iter 3: Added parse_target() — detects SSH (user@host:/path) vs local path, validates local exists, expands ~. Integrated into main(). T3 done, 31 tests passing.
[2026-04-08] Iter 4: Added get_screen_size() — tkinter for macOS/Linux, ctypes for Windows, per-platform taskbar offsets. Wired into main() config + dry-run output. T4 done, 39 tests passing.
