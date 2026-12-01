"""Tests for download location helpers."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from watchcompanion.downloads import (
    DOWNLOAD_FOLDER_NAME,
    get_download_write_dir,
    get_saved_location_message,
)


class TestDownloadHelpers:
    def test_get_download_write_dir_desktop(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            "watchcompanion.android.permissions.running_on_android",
            lambda: False,
        )
        monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

        app = SimpleNamespace(paths=SimpleNamespace(data=tmp_path / "app-data"))
        download_dir = get_download_write_dir(app)

        assert download_dir == tmp_path / "Downloads" / DOWNLOAD_FOLDER_NAME
        assert download_dir.is_dir()

    def test_get_download_write_dir_android_stages_privately(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            "watchcompanion.android.permissions.running_on_android",
            lambda: True,
        )

        app = SimpleNamespace(paths=SimpleNamespace(data=tmp_path / "app-data"))
        download_dir = get_download_write_dir(app)

        assert download_dir == tmp_path / "app-data" / "Watch"
        assert download_dir.is_dir()

    def test_get_saved_location_message_desktop(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            "watchcompanion.android.permissions.running_on_android",
            lambda: False,
        )

        staged = tmp_path / "song.mp3"
        staged.write_bytes(b"abc")
        app = SimpleNamespace()

        message = get_saved_location_message(app, str(staged))

        assert message == str(staged)

    def test_get_saved_location_message_android_publishes(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            "watchcompanion.android.permissions.running_on_android",
            lambda: True,
        )

        staged = tmp_path / "song.mp3"
        staged.write_bytes(b"abc")
        app = SimpleNamespace(_impl=MagicMock())

        monkeypatch.setattr(
            "watchcompanion.android.downloads.publish_to_public_downloads",
            lambda app_arg, path: f"Downloads/{DOWNLOAD_FOLDER_NAME}/song.mp3",
        )

        message = get_saved_location_message(app, str(staged))

        assert message == f"Downloads/{DOWNLOAD_FOLDER_NAME}/song.mp3"
        assert not staged.exists()
