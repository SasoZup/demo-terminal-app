"""Tests for termgrid CLI parsing (T1), layout parsing (T2), target parsing (T3),
screen size detection (T4), grid geometry (T5), macOS launcher (T6),
Linux launcher (T7), and Windows launcher (T8)."""

from __future__ import annotations

import os
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from termgrid import (
    GAP,
    _TASKBAR_OFFSETS,
    _build_cd_command,
    calculate_grid,
    get_screen_size,
    launch_linux,
    launch_macos,
    launch_windows,
    main,
    parse_args,
    parse_layout,
    parse_target,
)


class TestParseArgs:
    """Tests for CLI argument parsing."""

    def test_vertical_layout(self):
        args = parse_args(["3", "/tmp"])
        assert args.layout == "3"
        assert args.directory == "/tmp"
        assert args.dry_run is False

    def test_grid_layout(self):
        args = parse_args(["3x2", "."])
        assert args.layout == "3x2"
        assert args.directory == "."

    def test_ssh_target(self):
        args = parse_args(["2", "user@host:/path"])
        assert args.layout == "2"
        assert args.directory == "user@host:/path"

    def test_dry_run_flag(self):
        args = parse_args(["3", "/tmp", "--dry-run"])
        assert args.dry_run is True

    def test_missing_args_exits(self):
        with pytest.raises(SystemExit):
            parse_args([])

    def test_missing_directory_exits(self):
        with pytest.raises(SystemExit):
            parse_args(["3"])


class TestParseLayout:
    """Tests for layout string parsing (T2)."""

    def test_single_number_vertical(self):
        assert parse_layout("3") == (3, 1)

    def test_grid_format(self):
        assert parse_layout("3x2") == (3, 2)

    def test_single_col(self):
        assert parse_layout("1") == (1, 1)

    def test_max_grid(self):
        assert parse_layout("10x10") == (10, 10)

    def test_zero_cols_rejected(self):
        with pytest.raises(ValueError, match="positive"):
            parse_layout("0")

    def test_zero_rows_rejected(self):
        with pytest.raises(ValueError, match="positive"):
            parse_layout("3x0")

    def test_exceeds_max_cols(self):
        with pytest.raises(ValueError, match="exceeds maximum"):
            parse_layout("11")

    def test_exceeds_max_rows(self):
        with pytest.raises(ValueError, match="exceeds maximum"):
            parse_layout("3x11")

    def test_negative_rejected(self):
        with pytest.raises(ValueError, match="Invalid layout"):
            parse_layout("-1")

    def test_non_numeric_rejected(self):
        with pytest.raises(ValueError, match="Invalid layout"):
            parse_layout("abc")

    def test_empty_string_rejected(self):
        with pytest.raises(ValueError, match="Invalid layout"):
            parse_layout("")

    def test_float_rejected(self):
        with pytest.raises(ValueError, match="Invalid layout"):
            parse_layout("3.5")


class TestParseTarget:
    """Tests for target string parsing (T3)."""

    def test_local_path_current_dir(self):
        is_remote, user_host, path = parse_target(".")
        assert is_remote is False
        assert user_host is None
        assert os.path.isabs(path) or path == os.path.expanduser(".")

    def test_local_path_tmp(self):
        is_remote, user_host, path = parse_target("/tmp")
        assert is_remote is False
        assert user_host is None
        assert path == "/tmp"

    def test_local_path_tilde(self):
        is_remote, user_host, path = parse_target("~")
        assert is_remote is False
        assert user_host is None
        assert path == os.path.expanduser("~")

    def test_local_path_nonexistent(self):
        with pytest.raises(ValueError, match="does not exist"):
            parse_target("/nonexistent/path/xyz")

    def test_ssh_target_basic(self):
        is_remote, user_host, path = parse_target("user@host:/path")
        assert is_remote is True
        assert user_host == "user@host"
        assert path == "/path"

    def test_ssh_target_nested_path(self):
        is_remote, user_host, path = parse_target("deploy@10.0.0.1:/var/www/app")
        assert is_remote is True
        assert user_host == "deploy@10.0.0.1"
        assert path == "/var/www/app"

    def test_ssh_target_home_relative(self):
        is_remote, user_host, path = parse_target("user@server:projects/myapp")
        assert is_remote is True
        assert user_host == "user@server"
        assert path == "projects/myapp"

    def test_ssh_target_empty_path_rejected(self):
        with pytest.raises(ValueError, match="must include a path"):
            parse_target("user@host:")


class TestGetScreenSize:
    """Tests for cross-platform screen size detection (T4)."""

    def _make_mock_tk(self, width: int, height: int) -> MagicMock:
        mock_tk_module = MagicMock()
        mock_root = MagicMock()
        mock_root.winfo_screenwidth.return_value = width
        mock_root.winfo_screenheight.return_value = height
        mock_tk_module.Tk.return_value = mock_root
        return mock_tk_module

    @patch("termgrid.platform.system", return_value="Darwin")
    def test_macos_uses_tkinter(self, _mock_sys):
        mock_tk = self._make_mock_tk(1920, 1080)
        with patch.dict("sys.modules", {"tkinter": mock_tk}):
            w, h = get_screen_size()
        assert w == 1920
        assert h == 1080 - 38  # macOS menu bar offset

    @patch("termgrid.platform.system", return_value="Linux")
    def test_linux_uses_tkinter(self, _mock_sys):
        mock_tk = self._make_mock_tk(2560, 1440)
        with patch.dict("sys.modules", {"tkinter": mock_tk}):
            w, h = get_screen_size()
        assert w == 2560
        assert h == 1440 - 28  # Linux panel offset

    @patch("termgrid.platform.system", return_value="Windows")
    def test_windows_uses_ctypes(self, _mock_sys):
        mock_ctypes = MagicMock()
        mock_ctypes.windll.user32.GetSystemMetrics.side_effect = lambda x: {
            0: 1920,
            1: 1080,
        }[x]
        with patch.dict("sys.modules", {"ctypes": mock_ctypes}):
            w, h = get_screen_size()
        assert w == 1920
        assert h == 1080 - 40  # Windows taskbar offset

    @patch("termgrid.platform.system", return_value="Darwin")
    def test_tkinter_failure_raises_runtime_error(self, _mock_sys):
        mock_tk = MagicMock()
        mock_tk.Tk.side_effect = Exception("no display")
        with patch.dict("sys.modules", {"tkinter": mock_tk}):
            with pytest.raises(RuntimeError, match="Cannot detect screen size"):
                get_screen_size()

    @patch("termgrid.platform.system", return_value="Windows")
    def test_windows_ctypes_failure_raises_runtime_error(self, _mock_sys):
        mock_ctypes = MagicMock()
        mock_ctypes.windll.user32.SetProcessDPIAware.side_effect = AttributeError(
            "no windll"
        )
        with patch.dict("sys.modules", {"ctypes": mock_ctypes}):
            with pytest.raises(RuntimeError, match="Cannot detect screen size"):
                get_screen_size()

    def test_taskbar_offsets_all_platforms(self):
        assert "Darwin" in _TASKBAR_OFFSETS
        assert "Linux" in _TASKBAR_OFFSETS
        assert "Windows" in _TASKBAR_OFFSETS
        for system, (ox, oy) in _TASKBAR_OFFSETS.items():
            assert ox >= 0, f"{system} x-offset negative"
            assert oy >= 0, f"{system} y-offset negative"

    @patch("termgrid.platform.system", return_value="FreeBSD")
    def test_unknown_platform_no_offset(self, _mock_sys):
        mock_tk = self._make_mock_tk(1920, 1080)
        with patch.dict("sys.modules", {"tkinter": mock_tk}):
            w, h = get_screen_size()
        assert w == 1920
        assert h == 1080  # No offset for unknown platform


class TestCalculateGrid:
    """Tests for grid geometry calculator (T5)."""

    def test_single_tile_fills_screen(self):
        tiles = calculate_grid(1, 1, 1920, 1080)
        assert len(tiles) == 1
        x, y, w, h = tiles[0]
        assert (x, y) == (0, 0)
        assert w == 1920
        assert h == 1080

    def test_two_cols_one_row(self):
        tiles = calculate_grid(2, 1, 1920, 1080)
        assert len(tiles) == 2
        x0, y0, w0, h0 = tiles[0]
        x1, y1, w1, h1 = tiles[1]
        assert (x0, y0) == (0, 0)
        assert h0 == 1080
        assert w0 == (1920 - GAP) // 2
        assert x1 == w0 + GAP
        assert y1 == 0
        assert w1 == w0

    def test_three_by_two_grid(self):
        tiles = calculate_grid(3, 2, 1920, 1080)
        assert len(tiles) == 6
        # First tile at origin
        assert tiles[0][:2] == (0, 0)
        # Last tile (col=2, row=1) offset correctly
        tile_w = (1920 - GAP * 2) // 3
        tile_h = (1080 - GAP) // 2
        expected_x = 2 * (tile_w + GAP)
        expected_y = 1 * (tile_h + GAP)
        assert tiles[5] == (expected_x, expected_y, tile_w, tile_h)

    def test_tiles_have_correct_count(self):
        tiles = calculate_grid(4, 3, 2560, 1440)
        assert len(tiles) == 12

    def test_no_overlap(self):
        tiles = calculate_grid(3, 3, 900, 900)
        for i, (x1, y1, w1, h1) in enumerate(tiles):
            for j, (x2, y2, w2, h2) in enumerate(tiles):
                if i >= j:
                    continue
                # No horizontal overlap or no vertical overlap
                assert (
                    x1 + w1 <= x2 or x2 + w2 <= x1 or y1 + h1 <= y2 or y2 + h2 <= y1
                ), f"Tiles {i} and {j} overlap"

    def test_gap_between_adjacent_tiles(self):
        tiles = calculate_grid(2, 2, 1000, 1000)
        # Tiles [0] and [1] are horizontally adjacent (row 0)
        x0, _, w0, _ = tiles[0]
        x1, _, _, _ = tiles[1]
        assert x1 - (x0 + w0) == GAP

    def test_custom_gap(self):
        tiles = calculate_grid(2, 1, 1000, 500, gap=10)
        x0, _, w0, _ = tiles[0]
        x1, _, _, _ = tiles[1]
        assert x1 - (x0 + w0) == 10

    def test_order_is_row_major(self):
        """Tiles should be ordered row by row: (0,0), (1,0), (2,0), (0,1), ..."""
        tiles = calculate_grid(3, 2, 900, 600)
        # First row: x increases
        assert tiles[0][0] < tiles[1][0] < tiles[2][0]
        # All first-row tiles have same y
        assert tiles[0][1] == tiles[1][1] == tiles[2][1]
        # Second row starts at higher y
        assert tiles[3][1] > tiles[0][1]


class TestMain:
    """Tests for main entry point."""

    @pytest.fixture(autouse=True)
    def _mock_screen(self):
        """Mock screen size for all main() tests."""
        with patch("termgrid.get_screen_size", return_value=(1920, 1042)):
            yield

    def test_dry_run_prints_config(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["3x2", "/tmp", "--dry-run"])
        assert exc_info.value.code == 0
        output = capsys.readouterr().out
        assert "layout: 3x2" in output
        assert "grid: 3x2" in output
        assert "cols: 3" in output
        assert "rows: 2" in output
        assert "path: /tmp" in output
        assert "screen: 1920x1042" in output
        assert "tiles: 6" in output
        assert "dry_run: True" in output
        assert "tile positions:" in output
        assert "[0] x=0 y=0" in output

    @patch("termgrid.platform.system", return_value="Darwin")
    @patch("termgrid.launch_macos")
    def test_normal_run_calls_launcher(self, mock_launch, _mock_sys):
        main(["2", "."])
        mock_launch.assert_called_once()

    def test_invalid_layout_exits(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["0", "/tmp"])
        assert exc_info.value.code == 1

    def test_invalid_target_exits(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["3", "/nonexistent/path/xyz"])
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "does not exist" in err

    def test_dry_run_ssh_target(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["2", "user@host:/app", "--dry-run"])
        assert exc_info.value.code == 0
        output = capsys.readouterr().out
        assert "is_remote: True" in output
        assert "user_host: user@host" in output
        assert "path: /app" in output
        assert 'command: ssh user@host -t "cd /app && $SHELL"' in output

    def test_dry_run_local_shows_cd_command(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["2", "/tmp", "--dry-run"])
        assert exc_info.value.code == 0
        output = capsys.readouterr().out
        assert "command: cd /tmp" in output

    def test_screen_error_exits(self, capsys):
        with patch("termgrid.get_screen_size", side_effect=RuntimeError("no display")):
            with pytest.raises(SystemExit) as exc_info:
                main(["2", "/tmp"])
            assert exc_info.value.code == 1
            err = capsys.readouterr().err
            assert "no display" in err

    @patch("termgrid.platform.system", return_value="Darwin")
    @patch("termgrid.launch_macos")
    def test_main_calls_macos_launcher(self, mock_launch, _mock_sys):
        main(["2", "/tmp"])
        mock_launch.assert_called_once()
        args = mock_launch.call_args
        tiles = args[0][0]
        assert len(tiles) == 2
        assert args[0][1] is False  # is_remote
        assert args[0][2] is None  # user_host
        assert args[0][3] == "/tmp"  # path

    @patch("termgrid.platform.system", return_value="Linux")
    @patch("termgrid.launch_linux")
    def test_main_calls_linux_launcher(self, mock_launch, _mock_sys):
        main(["3", "/tmp"])
        mock_launch.assert_called_once()
        args = mock_launch.call_args
        tiles = args[0][0]
        assert len(tiles) == 3
        assert args[0][1] is False  # is_remote
        assert args[0][3] == "/tmp"  # path

    @patch("termgrid.platform.system", return_value="FakeOS")
    def test_main_unsupported_platform_exits(self, _mock_sys, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["2", "/tmp"])
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "unsupported platform" in err

    @patch("termgrid.platform.system", return_value="Darwin")
    @patch(
        "termgrid.launch_macos",
        side_effect=RuntimeError("osascript not found"),
    )
    def test_launcher_runtime_error_exits(self, _mock_launch, _mock_sys, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["2", "/tmp"])
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "osascript not found" in err

    @patch("termgrid.platform.system", return_value="Darwin")
    @patch(
        "termgrid.launch_macos",
        side_effect=PermissionError("access denied"),
    )
    def test_launcher_permission_error_exits(self, _mock_launch, _mock_sys, capsys):
        with pytest.raises(SystemExit) as exc_info:
            main(["2", "/tmp"])
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "permission denied" in err


class TestBuildCdCommand:
    """Tests for _build_cd_command helper."""

    def test_local_path(self):
        cmd = _build_cd_command(False, None, "/tmp")
        assert cmd == "cd /tmp"

    def test_ssh_target(self):
        cmd = _build_cd_command(True, "user@host", "/app")
        assert cmd == 'ssh user@host -t "cd /app && $SHELL"'


class TestLaunchMacos:
    """Tests for macOS launcher (T6)."""

    @patch("termgrid.shutil.which", return_value=None)
    def test_missing_osascript_raises(self, mock_which):
        tiles = [(0, 0, 100, 100)]
        with pytest.raises(RuntimeError, match="osascript not found"):
            launch_macos(tiles, False, None, "/tmp")

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_launches_correct_number_of_windows(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 960, 1080), (964, 0, 960, 1080)]
        launch_macos(tiles, False, None, "/tmp")
        assert mock_run.call_count == 2

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_applescript_contains_bounds(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 960, 540)]
        launch_macos(tiles, False, None, "/tmp")
        script_arg = mock_run.call_args[0][0][2]  # osascript -e <script>
        assert "{0, 0, 960, 540}" in script_arg

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_applescript_contains_cd_for_local(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 100, 100)]
        launch_macos(tiles, False, None, "/tmp")
        script_arg = mock_run.call_args[0][0][2]
        assert "cd /tmp" in script_arg

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_applescript_contains_ssh_for_remote(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 100, 100)]
        launch_macos(tiles, True, "user@host", "/app")
        script_arg = mock_run.call_args[0][0][2]
        assert "ssh user@host" in script_arg
        assert "cd /app" in script_arg

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_delay_between_windows(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 100, 100), (104, 0, 100, 100), (208, 0, 100, 100)]
        launch_macos(tiles, False, None, "/tmp")
        # Should sleep between tiles, not after the last one
        assert mock_sleep.call_count == 2
        mock_sleep.assert_called_with(0.5)

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_single_tile_no_delay(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 1920, 1080)]
        launch_macos(tiles, False, None, "/tmp")
        mock_sleep.assert_not_called()

    @patch("termgrid.shutil.which", return_value="/usr/bin/osascript")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    def test_calls_osascript(self, mock_run, mock_sleep, _w):
        tiles = [(0, 0, 100, 100)]
        launch_macos(tiles, False, None, "/tmp")
        cmd = mock_run.call_args[0][0]
        assert cmd[0] == "osascript"
        assert cmd[1] == "-e"


class TestLaunchLinux:
    """Tests for Linux launcher (T7)."""

    @patch("termgrid.shutil.which", return_value=None)
    def test_missing_gnome_terminal_raises(self, mock_which):
        tiles = [(0, 0, 100, 100)]
        with pytest.raises(RuntimeError, match="gnome-terminal not found"):
            launch_linux(tiles, False, None, "/tmp")

    @patch(
        "termgrid.shutil.which",
        side_effect=lambda cmd: None if cmd == "xdotool" else "/usr/bin/gnome-terminal",
    )
    def test_missing_xdotool_raises(self, mock_which):
        tiles = [(0, 0, 100, 100)]
        with pytest.raises(RuntimeError, match="xdotool not found"):
            launch_linux(tiles, False, None, "/tmp")

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    @patch("termgrid.subprocess.Popen")
    def test_launches_correct_number_of_windows(
        self, mock_popen, mock_run, mock_sleep, _mock_which
    ):
        mock_run.return_value = MagicMock(stdout="12345\n", returncode=0)
        tiles = [(0, 0, 960, 1080), (964, 0, 960, 1080)]
        launch_linux(tiles, False, None, "/tmp")
        assert mock_popen.call_count == 2

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    @patch("termgrid.subprocess.Popen")
    def test_calls_gnome_terminal(self, mock_popen, mock_run, mock_sleep, _mock_which):
        mock_run.return_value = MagicMock(stdout="12345\n", returncode=0)
        tiles = [(0, 0, 100, 100)]
        launch_linux(tiles, False, None, "/tmp")
        cmd = mock_popen.call_args[0][0]
        assert cmd[0] == "gnome-terminal"

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    @patch("termgrid.subprocess.Popen")
    def test_sets_gdk_backend_env(self, mock_popen, mock_run, mock_sleep, _mock_which):
        mock_run.return_value = MagicMock(stdout="12345\n", returncode=0)
        tiles = [(0, 0, 100, 100)]
        launch_linux(tiles, False, None, "/tmp")
        env = mock_popen.call_args[1]["env"]
        assert env["GDK_BACKEND"] == "x11"

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    @patch("termgrid.subprocess.Popen")
    def test_xdotool_positions_window(
        self, mock_popen, mock_run, mock_sleep, _mock_which
    ):
        mock_run.return_value = MagicMock(stdout="99999\n", returncode=0)
        tiles = [(100, 200, 800, 600)]
        launch_linux(tiles, False, None, "/tmp")
        # xdotool search + windowmove + windowsize = 3 calls
        assert mock_run.call_count == 3
        move_call = mock_run.call_args_list[1]
        assert move_call[0][0] == ["xdotool", "windowmove", "99999", "100", "200"]
        size_call = mock_run.call_args_list[2]
        assert size_call[0][0] == ["xdotool", "windowsize", "99999", "800", "600"]

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    @patch("termgrid.subprocess.Popen")
    def test_ssh_command_in_terminal(
        self, mock_popen, mock_run, mock_sleep, _mock_which
    ):
        mock_run.return_value = MagicMock(stdout="12345\n", returncode=0)
        tiles = [(0, 0, 100, 100)]
        launch_linux(tiles, True, "user@host", "/app")
        cmd = mock_popen.call_args[0][0]
        shell_arg = cmd[4]  # ["gnome-terminal", "--", "bash", "-c", shell_cmd]
        assert "ssh user@host" in shell_arg
        assert "cd /app" in shell_arg

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch(
        "termgrid.subprocess.run",
        side_effect=subprocess.CalledProcessError(1, "xdotool"),
    )
    @patch("termgrid.subprocess.Popen")
    def test_xdotool_failure_does_not_crash(
        self, mock_popen, mock_run, mock_sleep, _mock_which
    ):
        """If xdotool fails, the window still launches (best-effort positioning)."""
        tiles = [(0, 0, 100, 100)]
        launch_linux(tiles, False, None, "/tmp")  # Should not raise
        assert mock_popen.call_count == 1

    @patch("termgrid.shutil.which", return_value="/usr/bin/found")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.run")
    @patch("termgrid.subprocess.Popen")
    def test_delay_between_windows(self, mock_popen, mock_run, mock_sleep, _mock_which):
        mock_run.return_value = MagicMock(stdout="12345\n", returncode=0)
        tiles = [(0, 0, 100, 100), (104, 0, 100, 100)]
        launch_linux(tiles, False, None, "/tmp")
        # sleep called once per tile (0.8s each)
        assert mock_sleep.call_count == 2


class TestLaunchWindows:
    """Tests for Windows launcher (T8)."""

    @patch("termgrid.shutil.which", return_value=None)
    def test_missing_powershell_raises(self, mock_which):
        tiles = [(0, 0, 100, 100)]
        with pytest.raises(RuntimeError, match="powershell.exe not found"):
            launch_windows(tiles, False, None, "C:\\tmp")

    def _make_mock_ctypes(self, target_title="termgrid-0-0"):
        """Create a mock ctypes module with windll.user32 methods."""
        mock_ctypes = MagicMock()
        mock_user32 = mock_ctypes.windll.user32

        # Make EnumWindows call the callback with a fake hwnd
        def enum_windows_side_effect(callback, lparam):
            callback(12345, 0)
            return True

        mock_user32.EnumWindows.side_effect = enum_windows_side_effect
        mock_user32.GetWindowTextLengthW.return_value = 20
        mock_user32.GetWindowTextW = MagicMock()

        # Use a real simple class for c_void_p so .value works naturally
        class FakeVoidP:
            def __init__(self, val=0):
                self.value = val

        mock_ctypes.c_void_p = FakeVoidP
        mock_ctypes.c_bool = int
        mock_ctypes.create_unicode_buffer = MagicMock(
            return_value=MagicMock(value=target_title)
        )

        # WINFUNCTYPE returns a decorator that returns the function as-is
        mock_ctypes.WINFUNCTYPE = MagicMock(return_value=lambda f: f)

        return mock_ctypes

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_ctypes_unavailable_raises(self, mock_popen, mock_sleep, _w):
        """RuntimeError when ctypes.windll is unavailable (non-Windows)."""
        with patch.dict("sys.modules", {"ctypes": None, "ctypes.wintypes": None}):
            with pytest.raises(RuntimeError, match="ctypes.windll unavailable"):
                launch_windows([(0, 0, 100, 100)], False, None, "C:\\tmp")

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_launches_correct_number_of_windows(self, mock_popen, mock_sleep, _w):
        mock_ctypes = self._make_mock_ctypes()
        # create_unicode_buffer must return a title that matches any "termgrid-*" pattern
        call_count = {"n": 0}
        titles = ["termgrid-0-0", "termgrid-964-0"]

        def dynamic_buf(size):
            title = titles[min(call_count["n"], len(titles) - 1)]
            call_count["n"] += 1
            return MagicMock(value=title)

        mock_ctypes.create_unicode_buffer = dynamic_buf
        with patch.dict(
            "sys.modules", {"ctypes": mock_ctypes, "ctypes.wintypes": MagicMock()}
        ):
            tiles = [(0, 0, 960, 1080), (964, 0, 960, 1080)]
            launch_windows(tiles, False, None, "C:\\tmp")
        assert mock_popen.call_count == 2

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_calls_powershell(self, mock_popen, mock_sleep, _w):
        mock_ctypes = self._make_mock_ctypes()
        with patch.dict(
            "sys.modules", {"ctypes": mock_ctypes, "ctypes.wintypes": MagicMock()}
        ):
            tiles = [(0, 0, 100, 100)]
            launch_windows(tiles, False, None, "C:\\tmp")
        cmd = mock_popen.call_args[0][0]
        assert cmd[0] == "powershell.exe"
        assert "-NoExit" in cmd

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_create_new_console_flag(self, mock_popen, mock_sleep, _w):
        mock_ctypes = self._make_mock_ctypes()
        with patch.dict(
            "sys.modules", {"ctypes": mock_ctypes, "ctypes.wintypes": MagicMock()}
        ):
            tiles = [(0, 0, 100, 100)]
            launch_windows(tiles, False, None, "C:\\tmp")
        assert mock_popen.call_args[1]["creationflags"] == 0x00000010

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_sets_dpi_aware(self, mock_popen, mock_sleep, _w):
        mock_ctypes = self._make_mock_ctypes()
        with patch.dict(
            "sys.modules", {"ctypes": mock_ctypes, "ctypes.wintypes": MagicMock()}
        ):
            tiles = [(0, 0, 100, 100)]
            launch_windows(tiles, False, None, "C:\\tmp")
        mock_ctypes.windll.user32.SetProcessDPIAware.assert_called_once()

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_ssh_command_in_powershell(self, mock_popen, mock_sleep, _w):
        mock_ctypes = self._make_mock_ctypes()
        with patch.dict(
            "sys.modules", {"ctypes": mock_ctypes, "ctypes.wintypes": MagicMock()}
        ):
            tiles = [(0, 0, 100, 100)]
            launch_windows(tiles, True, "user@host", "/app")
        cmd = mock_popen.call_args[0][0]
        ps_cmd = cmd[3]  # -Command argument
        assert "ssh user@host" in ps_cmd
        assert "cd /app" in ps_cmd

    @patch("termgrid.shutil.which", return_value="/usr/bin/powershell.exe")
    @patch("termgrid.time.sleep")
    @patch("termgrid.subprocess.Popen")
    def test_sets_unique_window_title(self, mock_popen, mock_sleep, _w):
        mock_ctypes = self._make_mock_ctypes(target_title="termgrid-50-100")
        with patch.dict(
            "sys.modules", {"ctypes": mock_ctypes, "ctypes.wintypes": MagicMock()}
        ):
            tiles = [(50, 100, 800, 600)]
            launch_windows(tiles, False, None, "C:\\tmp")
        cmd = mock_popen.call_args[0][0]
        ps_cmd = cmd[3]
        assert "termgrid-50-100" in ps_cmd

    @patch("termgrid.platform.system", return_value="Windows")
    @patch("termgrid.launch_windows")
    def test_main_calls_windows_launcher(self, mock_launch, _mock_sys):
        with patch("termgrid.get_screen_size", return_value=(1920, 1040)):
            main(["2", "user@host:/app"])
        mock_launch.assert_called_once()
        args = mock_launch.call_args[0]
        assert len(args[0]) == 2  # 2 tiles
        assert args[1] is True  # is_remote
        assert args[2] == "user@host"
        assert args[3] == "/app"
