"""Tests for file manager screen helpers and navigation logic."""

from __future__ import annotations

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

fake_toga = SimpleNamespace(
    Box=type(
        "FakeBox",
        (),
        {
            "__init__": lambda self, *a, style=None, **k: setattr(self, "style", style or {}),
            "add": lambda self, c: None,
        },
    ),
    Button=type("FakeButton", (), {"__init__": lambda self, *a, **k: None}),
    Label=type("FakeLabel", (), {"__init__": lambda self, *a, **k: setattr(self, "text", k.get("text", ""))}),
    TextInput=type("FakeTextInput", (), {"__init__": lambda self, *a, **k: setattr(self, "value", "")}),
    DetailedList=type("FakeDetailedList", (), {"__init__": lambda self, *a, **k: setattr(self, "data", [])}),
    QuestionDialog=type("FakeDialog", (), {"__init__": lambda self, *a, **k: None}),
    App=SimpleNamespace(app=None),
)

sys.modules.setdefault("toga", fake_toga)
sys.modules.setdefault("toga.style", SimpleNamespace(Pack=lambda **kwargs: kwargs))
sys.modules.setdefault(
    "toga.style.pack",
    SimpleNamespace(CENTER="center", COLUMN="column", LEFT="left", ROW="row"),
)

from watchcompanion.ui.screens.file_manager_screen import (  # noqa: E402
    FileManagerScreen,
    _format_size,
    _join_path,
    _row_name,
    _truncate_path,
)


class TestPathHelpers:
    def test_join_path_root(self):
        assert _join_path("/", "music") == "/music"

    def test_join_path_nested(self):
        assert _join_path("/music", "albums") == "/music/albums"

    def test_format_size_bytes(self):
        assert _format_size(512) == "512 B"

    def test_format_size_kilobytes(self):
        assert _format_size(2048) == "2.0 KB"

    def test_format_size_megabytes(self):
        assert _format_size(2 * 1024 * 1024) == "2.0 MB"

    def test_truncate_path_short(self):
        assert _truncate_path("/short") == "/short"

    def test_truncate_path_long(self):
        path = "/very/long/path/to/a/deep/nested/directory/structure"
        result = _truncate_path(path, max_len=20)
        assert result.startswith("...")
        assert len(result) == 20


class TestRowName:
    def test_row_name_directory(self):
        row = SimpleNamespace(title="\u25B8 music")
        assert _row_name(row) == "music"

    def test_row_name_file(self):
        row = SimpleNamespace(title="track.mp3")
        assert _row_name(row) == "track.mp3"

    def test_row_name_dict(self):
        row = {"title": "\u25B8 docs"}
        assert _row_name(row) == "docs"


class TestFileManagerNavigation:
    @pytest.fixture
    def screen(self):
        controllers = MagicMock()
        controllers.file = MagicMock()
        screen = object.__new__(FileManagerScreen)
        screen._controllers = controllers
        screen._file_ctrl = controllers.file
        screen._current_path = "/"
        screen._selected_file = None
        screen._entries = []
        screen._loop = None
        screen._mkdir_input = SimpleNamespace(value="")
        screen.path_label = SimpleNamespace(text="/")
        screen.status_label = SimpleNamespace(text="", style=SimpleNamespace(color=None))
        screen.download_btn = SimpleNamespace(enabled=False)
        screen.delete_btn = SimpleNamespace(enabled=False)
        screen.upload_btn = SimpleNamespace(enabled=True)
        return screen

    def test_entry_for_row_finds_directory(self, screen):
        screen._entries = [
            {"name": "music", "size": 0, "is_dir": True},
            {"name": "readme.txt", "size": 100, "is_dir": False},
        ]
        row = SimpleNamespace(title="\u25B8 music")
        entry = screen._entry_for_row(row)
        assert entry["name"] == "music"
        assert entry["is_dir"] is True

    def test_on_entry_selected_navigates_into_directory(self, screen):
        screen._entries = [{"name": "music", "size": 0, "is_dir": True}]
        screen.list_current_directory = MagicMock()
        widget = SimpleNamespace(
            selection=SimpleNamespace(title="\u25B8 music"),
        )

        screen._on_entry_selected(widget)

        assert screen._current_path == "/music"
        screen.list_current_directory.assert_called_once()

    def test_on_entry_selected_selects_file(self, screen):
        screen._entries = [{"name": "song.mp3", "size": 1024, "is_dir": False}]
        screen.list_current_directory = MagicMock()
        widget = SimpleNamespace(selection=SimpleNamespace(title="song.mp3"))

        screen._on_entry_selected(widget)

        assert screen._current_path == "/"
        assert screen._selected_file["name"] == "song.mp3"
        screen.list_current_directory.assert_not_called()

    def test_navigate_up_from_subdirectory(self, screen):
        screen._current_path = "/music/albums"
        screen.list_current_directory = MagicMock()

        screen._handle_up()

        assert screen._current_path == "/music"
        screen.list_current_directory.assert_called_once()
