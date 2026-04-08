"""Tests for termgrid CLI parsing (T1), layout parsing (T2), target parsing (T3),
and screen size detection (T4)."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

from termgrid import (
    _TASKBAR_OFFSETS,
    get_screen_size,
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
        assert "dry_run: True" in output

    def test_normal_run_prints_config(self, capsys):
        main(["2", "."])
        output = capsys.readouterr().out
        assert "layout: 2" in output
        assert "grid: 2x1" in output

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

    def test_screen_error_exits(self, capsys):
        with patch("termgrid.get_screen_size", side_effect=RuntimeError("no display")):
            with pytest.raises(SystemExit) as exc_info:
                main(["2", "/tmp"])
            assert exc_info.value.code == 1
            err = capsys.readouterr().err
            assert "no display" in err
