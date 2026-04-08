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
import shutil
import subprocess
import sys
import time

MAX_GRID = 10
GAP = 4  # Pixels between tiles.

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


def calculate_grid(
    cols: int,
    rows: int,
    screen_w: int,
    screen_h: int,
    gap: int = GAP,
) -> list[tuple[int, int, int, int]]:
    """Return a list of (x, y, w, h) rects for a cols×rows grid.

    Tiles are distributed evenly across *screen_w* × *screen_h* with
    *gap* pixels of spacing between adjacent tiles (not on the outer edges).
    """
    total_gap_x = gap * (cols - 1)
    total_gap_y = gap * (rows - 1)
    tile_w = (screen_w - total_gap_x) // cols
    tile_h = (screen_h - total_gap_y) // rows

    rects: list[tuple[int, int, int, int]] = []
    for row in range(rows):
        for col in range(cols):
            x = col * (tile_w + gap)
            y = row * (tile_h + gap)
            rects.append((x, y, tile_w, tile_h))
    return rects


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


def _build_cd_command(is_remote: bool, user_host: str | None, path: str) -> str:
    """Build the shell command to run inside a terminal tile.

    For local paths: ``cd /path``
    For SSH targets: ``ssh user@host -t "cd /path && $SHELL"``
    """
    if is_remote:
        return f'ssh {user_host} -t "cd {path} && $SHELL"'
    return f"cd {path}"


def launch_macos(
    tiles: list[tuple[int, int, int, int]],
    is_remote: bool,
    user_host: str | None,
    path: str,
) -> None:
    """Launch terminal tiles on macOS using AppleScript via osascript.

    Each tile gets its own Terminal.app window, positioned and sized
    to the tile rect. A short delay between windows allows Terminal
    to settle before positioning.

    Raises RuntimeError if osascript is not available.
    """
    if not shutil.which("osascript"):
        raise RuntimeError(
            "osascript not found. This launcher requires macOS with Terminal.app."
        )
    cd_cmd = _build_cd_command(is_remote, user_host, path)

    for i, (x, y, w, h) in enumerate(tiles):
        # AppleScript bounds are {x1, y1, x2, y2}
        x2 = x + w
        y2 = y + h
        script = (
            'tell application "Terminal"\n'
            f'  do script "{cd_cmd}"\n'
            "  activate\n"
            f"  set bounds of front window to {{{x}, {y}, {x2}, {y2}}}\n"
            "end tell"
        )
        subprocess.run(
            ["osascript", "-e", script],
            check=True,
            capture_output=True,
        )
        # Brief delay between windows to let Terminal settle
        if i < len(tiles) - 1:
            time.sleep(0.5)


def launch_linux(
    tiles: list[tuple[int, int, int, int]],
    is_remote: bool,
    user_host: str | None,
    path: str,
) -> None:
    """Launch terminal tiles on Linux using gnome-terminal + xdotool.

    Each tile gets its own gnome-terminal window. After launching,
    xdotool is used to find the new window and position/resize it.
    Falls back to GDK_BACKEND=x11 to handle Wayland environments.

    Raises RuntimeError if gnome-terminal or xdotool is not available.
    """
    if not shutil.which("gnome-terminal"):
        raise RuntimeError(
            "gnome-terminal not found. Install it or use a supported terminal."
        )
    if not shutil.which("xdotool"):
        raise RuntimeError("xdotool not found. Install it: sudo apt install xdotool")

    cd_cmd = _build_cd_command(is_remote, user_host, path)
    env = {**os.environ, "GDK_BACKEND": "x11"}

    for i, (x, y, w, h) in enumerate(tiles):
        # Launch gnome-terminal with the cd command
        shell_cmd = f"{cd_cmd} && exec bash"
        subprocess.Popen(
            ["gnome-terminal", "--", "bash", "-c", shell_cmd],
            env=env,
        )
        # Wait for the window to appear
        time.sleep(0.8)

        # Find the most recently created terminal window
        try:
            result = subprocess.run(
                ["xdotool", "search", "--name", "Terminal", "--onlyvisible"],
                capture_output=True,
                text=True,
                check=True,
            )
            window_ids = result.stdout.strip().split("\n")
            if not window_ids or not window_ids[-1]:
                continue
            wid = window_ids[-1]

            # Position and resize the window
            subprocess.run(
                ["xdotool", "windowmove", wid, str(x), str(y)],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["xdotool", "windowsize", wid, str(w), str(h)],
                check=True,
                capture_output=True,
            )
        except subprocess.CalledProcessError:
            # Best-effort positioning; window still launches
            pass


def launch_windows(
    tiles: list[tuple[int, int, int, int]],
    is_remote: bool,
    user_host: str | None,
    path: str,
) -> None:
    """Launch terminal tiles on Windows using PowerShell + ctypes window management.

    Each tile gets its own PowerShell console window, spawned with
    CREATE_NEW_CONSOLE. After spawning, EnumWindows is used to find
    the new console HWND and MoveWindow positions it to the tile rect.

    Raises RuntimeError if ctypes windll is unavailable (non-Windows).
    """
    if not shutil.which("powershell.exe"):
        raise RuntimeError(
            "powershell.exe not found. This launcher requires Windows with PowerShell."
        )

    try:
        import ctypes  # noqa: PLC0415
        import ctypes.wintypes  # noqa: PLC0415
    except (ImportError, AttributeError) as exc:
        raise RuntimeError(f"ctypes.windll unavailable (not Windows?): {exc}") from exc

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]

    # DPI awareness for correct pixel positioning
    try:
        user32.SetProcessDPIAware()
    except AttributeError:
        pass  # Pre-Vista fallback — positioning may be slightly off

    cd_cmd = _build_cd_command(is_remote, user_host, path)
    CREATE_NEW_CONSOLE = 0x00000010

    # Collect existing console window PIDs before launching
    for x, y, w, h in tiles:
        # Build PowerShell command that cd's and stays open
        ps_cmd = f'{cd_cmd}; $Host.UI.RawUI.WindowTitle = "termgrid-{x}-{y}"'

        subprocess.Popen(
            ["powershell.exe", "-NoExit", "-Command", ps_cmd],
            creationflags=CREATE_NEW_CONSOLE,
        )

        # Wait for the window to appear
        time.sleep(0.8)

        # Find the window by its unique title
        target_title = f"termgrid-{x}-{y}"
        hwnd_found = ctypes.c_void_p(0)

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)  # type: ignore[misc]
        def enum_callback(hwnd: int, _lparam: int) -> bool:
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if target_title in buf.value:
                    hwnd_found.value = hwnd  # type: ignore[assignment]
                    return False  # Stop enumeration
            return True

        user32.EnumWindows(enum_callback, 0)

        if hwnd_found.value:
            # MoveWindow(hwnd, x, y, width, height, bRepaint)
            user32.MoveWindow(
                hwnd_found.value,
                x,
                y,
                w,
                h,
                True,
            )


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

    tiles = calculate_grid(cols, rows, screen_w, screen_h)

    config = {
        "layout": args.layout,
        "grid": f"{cols}x{rows}",
        "cols": cols,
        "rows": rows,
        "is_remote": is_remote,
        "user_host": user_host,
        "path": path,
        "screen": f"{screen_w}x{screen_h}",
        "tiles": len(tiles),
        "dry_run": args.dry_run,
    }

    cmd = _build_cd_command(is_remote, user_host, path)

    if args.dry_run:
        print("termgrid — parsed configuration:")
        for key, value in config.items():
            print(f"  {key}: {value}")
        print(f"  command: {cmd}")
        print("tile positions:")
        for i, (x, y, w, h) in enumerate(tiles):
            print(f"  [{i}] x={x} y={y} w={w} h={h}")
        sys.exit(0)

    system = platform.system()
    try:
        if system == "Darwin":
            launch_macos(tiles, is_remote, user_host, path)
        elif system == "Linux":
            launch_linux(tiles, is_remote, user_host, path)
        elif system == "Windows":
            launch_windows(tiles, is_remote, user_host, path)
        else:
            print(f"Error: unsupported platform '{system}'", file=sys.stderr)
            sys.exit(1)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as exc:
        print(f"Error: command failed: {exc}", file=sys.stderr)
        sys.exit(1)
    except PermissionError as exc:
        print(f"Error: permission denied: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
