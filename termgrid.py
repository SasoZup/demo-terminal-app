#!/usr/bin/env python3
"""termgrid — cross-platform terminal grid launcher.

Opens multiple terminal windows arranged in a grid layout,
optionally connecting to remote hosts via SSH.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import sys

MAX_GRID = 10

# Taskbar / menu bar offsets per platform (pixels).
_TASKBAR_OFFSETS: dict[str, tuple[int, int]] = {
    "Darwin": (0, 38),  # macOS: menu bar at top
    "Linux": (0, 28),  # Linux: top panel
    "Windows": (0, 40),  # Windows: taskbar at bottom
}


def get_screen_size() -> tuple[int, int]:
    """Return usable screen area as (width, height) in pixels.

    Uses tkinter on macOS/Linux, ctypes on Windows.
    Subtracts estimated taskbar/menu bar offsets per platform.
    Raises RuntimeError if screen size cannot be determined.
    """
    system = platform.system()
    offset_x, offset_y = _TASKBAR_OFFSETS.get(system, (0, 0))

    if system == "Windows":
        try:
            import ctypes  # noqa: PLC0415

            ctypes.windll.user32.SetProcessDPIAware()  # type: ignore[attr-defined]
            width = ctypes.windll.user32.GetSystemMetrics(0)  # type: ignore[attr-defined]
            height = ctypes.windll.user32.GetSystemMetrics(1)  # type: ignore[attr-defined]
        except (AttributeError, OSError) as exc:
            raise RuntimeError(f"Cannot detect screen size on Windows: {exc}") from exc
    else:
        try:
            import tkinter as tk  # noqa: PLC0415

            root = tk.Tk()
            root.withdraw()
            width = root.winfo_screenwidth()
            height = root.winfo_screenheight()
            root.destroy()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"Cannot detect screen size (tkinter unavailable): {exc}"
            ) from exc

    usable_w = width - offset_x
    usable_h = height - offset_y

    if usable_w <= 0 or usable_h <= 0:
        raise RuntimeError(
            f"Computed usable screen size is non-positive: {usable_w}x{usable_h}"
        )

    return usable_w, usable_h


def parse_layout(layout: str) -> tuple[int, int]:
    """Parse a layout string into (cols, rows).

    Accepts "N" for N×1 vertical or "NxM" for N cols × M rows.
    Raises ValueError for invalid or out-of-range inputs.
    """
    match = re.fullmatch(r"(\d+)(?:x(\d+))?", layout)
    if not match:
        raise ValueError(
            f"Invalid layout '{layout}': use 'N' or 'NxM' (e.g. '3' or '3x2')"
        )
    cols = int(match.group(1))
    rows = int(match.group(2)) if match.group(2) else 1
    if cols <= 0 or rows <= 0:
        raise ValueError(f"Layout dimensions must be positive, got {cols}x{rows}")
    if cols > MAX_GRID or rows > MAX_GRID:
        raise ValueError(f"Layout {cols}x{rows} exceeds maximum {MAX_GRID}x{MAX_GRID}")
    return cols, rows


def parse_target(directory: str) -> tuple[bool, str | None, str]:
    """Parse a directory target into (is_remote, user_host, path).

    Accepts:
      - Local path: "/tmp", ".", "~/projects"
      - SSH target: "user@host:/path"

    For local paths, validates the path exists.
    Raises ValueError for invalid targets.
    """
    # SSH format: user@host:/path
    ssh_match = re.fullmatch(r"([^@]+@[^:]+):(.*)", directory)
    if ssh_match:
        user_host = ssh_match.group(1)
        path = ssh_match.group(2)
        if not path:
            raise ValueError(f"SSH target '{directory}' must include a path after ':'")
        return True, user_host, path

    # Local path
    expanded = os.path.expanduser(directory)
    if not os.path.isdir(expanded):
        raise ValueError(f"Local directory does not exist: {directory}")
    return False, None, expanded


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for termgrid."""
    parser = argparse.ArgumentParser(
        prog="termgrid",
        description="Launch a grid of terminal windows, optionally via SSH.",
        epilog="Examples:\n"
        "  termgrid 3 /tmp          # 3 vertical terminals in /tmp\n"
        "  termgrid 3x2 .           # 3×2 grid in current directory\n"
        "  termgrid 2 user@host:/p  # 2 SSH terminals\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "layout",
        help='Grid layout: "3" for 3×1 vertical, "3x2" for 3 cols × 2 rows.',
    )
    parser.add_argument(
        "directory",
        help="Local path or SSH target (user@host:/path).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the parsed configuration and exit without launching.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Entry point for termgrid."""
    args = parse_args(argv)

    try:
        cols, rows = parse_layout(args.layout)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    try:
        is_remote, user_host, path = parse_target(args.directory)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    try:
        screen_w, screen_h = get_screen_size()
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    config = {
        "layout": args.layout,
        "grid": f"{cols}x{rows}",
        "cols": cols,
        "rows": rows,
        "is_remote": is_remote,
        "user_host": user_host,
        "path": path,
        "screen": f"{screen_w}x{screen_h}",
        "dry_run": args.dry_run,
    }

    if args.dry_run:
        print("termgrid — parsed configuration:")
        for key, value in config.items():
            print(f"  {key}: {value}")
        sys.exit(0)

    print("termgrid — parsed configuration:")
    for key, value in config.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
