from __future__ import annotations

import logging
import os

import toga
from toga.style import Pack
from toga.style.pack import CENTER, COLUMN, LEFT, ROW

from ...downloads import DOWNLOAD_FOLDER_NAME, get_download_write_dir, get_saved_location_message
from ..theme import (
    COLOR_ERROR,
    COLOR_SUCCESS,
    PADDING_SMALL,
    PADDING_XS,
    pack_flex_button,
    pack_input,
    pack_muted,
    pack_primary_button,
    pack_screen_content,
    pack_section,
    pack_title,
)

logger = logging.getLogger(__name__)

_DIR_PREFIX = "\u25B8 "
_MAX_PATH_DISPLAY = 40


class FileManagerScreen(toga.Box):
    def __init__(self, controllers, style=None, **kwargs):
        super().__init__(style=style or pack_screen_content(), **kwargs)
        self._controllers = controllers
        self._file_ctrl = controllers.file if hasattr(controllers, "file") else None
        self._current_path = "/"
        self._selected_file = None
        self._entries = []
        self._loop = None
        self._build_ui()

    def _ensure_loop(self):
        if self._loop is None:
            try:
                app = toga.App.app
                self._loop = app.loop if app else None
            except Exception:
                self._loop = None
        return self._loop

    def _build_ui(self) -> None:
        self.add(toga.Label("SD Card Files", style=pack_title()))

        toolbar = toga.Box(style=pack_section())
        nav_row = toga.Box(style=Pack(direction=ROW, alignment=CENTER))

        self.up_btn = toga.Button(
            "\u2191 Up",
            on_press=self._handle_up,
            style=pack_flex_button(padding_right=PADDING_XS),
        )
        nav_row.add(self.up_btn)

        self.refresh_btn = toga.Button(
            "\u21bb Refresh",
            on_press=self._handle_refresh,
            style=pack_flex_button(),
        )
        nav_row.add(self.refresh_btn)

        toolbar.add(nav_row)

        mkdir_row = toga.Box(style=Pack(direction=ROW, padding_top=PADDING_XS))
        self._mkdir_input = toga.TextInput(
            placeholder="Folder name",
            style=pack_input(padding_right=PADDING_XS),
        )
        mkdir_row.add(self._mkdir_input)
        self._mkdir_confirm = toga.Button(
            "Create",
            on_press=self._handle_mkdir,
            style=pack_primary_button(),
        )
        mkdir_row.add(self._mkdir_confirm)
        toolbar.add(mkdir_row)
        self.add(toolbar)

        self.path_label = toga.Label(
            "/",
            style=pack_muted(text_align=LEFT, padding_bottom=PADDING_SMALL),
        )
        self.add(self.path_label)

        list_section = toga.Box(style=Pack(direction=COLUMN, flex=1))
        self.file_list = toga.DetailedList(
            data=[],
            primary_action=None,
            secondary_action=None,
            on_select=self._on_entry_selected,
            on_refresh=self._handle_refresh,
            style=Pack(flex=1),
        )
        list_section.add(self.file_list)
        self.add(list_section)

        action_row_a = toga.Box(
            style=Pack(direction=ROW, padding_bottom=PADDING_XS, alignment=CENTER)
        )
        self.upload_btn = toga.Button(
            "Upload",
            on_press=self._handle_upload,
            style=pack_flex_button(padding_right=PADDING_XS),
        )
        action_row_a.add(self.upload_btn)

        self.download_btn = toga.Button(
            "Download",
            on_press=self._handle_download,
            enabled=False,
            style=pack_flex_button(),
        )
        action_row_a.add(self.download_btn)
        self.add(action_row_a)

        action_row_b = toga.Box(
            style=Pack(direction=ROW, padding_bottom=PADDING_SMALL, alignment=CENTER)
        )
        self.delete_btn = toga.Button(
            "Delete",
            on_press=self._handle_delete,
            enabled=False,
            style=pack_flex_button(),
        )
        action_row_b.add(self.delete_btn)
        self.add(action_row_b)

        self.status_label = toga.Label(
            "Connect to watch and browse files",
            style=pack_muted(text_align=CENTER, padding_bottom=PADDING_XS),
        )
        self.add(self.status_label)

    def on_connection_state_changed(self, connected: bool) -> None:
        if not connected:
            self._entries = []
            self.file_list.data = []
            self._set_path_label("/")
            self._current_path = "/"
            self._selected_file = None
            self._update_buttons()
            self.status_label.text = "Disconnected"

    def list_current_directory(self) -> None:
        if not self._file_ctrl:
            self.status_label.text = "File manager not available"
            return
        loop = self._ensure_loop()
        self._selected_file = None
        self._update_buttons()
        self.status_label.text = "Loading..."
        self._file_ctrl.list_directory(
            self._current_path,
            on_result=lambda entries: loop.call_soon_threadsafe(self._on_list_result, entries) if loop else self._on_list_result(entries),
            on_error=lambda msg: loop.call_soon_threadsafe(self._on_list_error, msg) if loop else self._on_list_error(msg),
        )

    def _on_list_result(self, entries: list) -> None:
        self._entries = entries
        list_data = []
        for e in entries:
            title = f"{_DIR_PREFIX}{e['name']}" if e["is_dir"] else e["name"]
            subtitle = "Directory" if e["is_dir"] else _format_size(e["size"])
            list_data.append({"title": title, "subtitle": subtitle})
        self.file_list.data = list_data
        self.status_label.text = f"{len(entries)} item(s)"
        self._selected_file = None
        self._update_buttons()

    def _on_list_error(self, message: str) -> None:
        self.status_label.text = f"Error: {message}"
        self.status_label.style.color = COLOR_ERROR

    def _on_entry_selected(self, widget, **kwargs) -> None:
        row = widget.selection
        if row is None:
            self._selected_file = None
            self._update_buttons()
            return

        entry = self._entry_for_row(row)
        if entry is None:
            self._selected_file = None
            self._update_buttons()
            return

        if entry["is_dir"]:
            self._navigate_to(entry["name"])
            return

        self._selected_file = entry
        self._update_buttons()

    def _entry_for_row(self, row) -> dict | None:
        name = _row_name(row)
        for entry in self._entries:
            if entry["name"] == name:
                return entry
        return None

    def _handle_up(self, widget=None) -> None:
        if self._current_path == "/":
            return
        parent = os.path.dirname(self._current_path.rstrip("/"))
        if not parent:
            parent = "/"
        self._navigate_to(parent, absolute=True)

    def _handle_refresh(self, widget=None) -> None:
        self.list_current_directory()

    def _handle_mkdir(self, widget=None) -> None:
        if not self._file_ctrl:
            return
        name = self._mkdir_input.value.strip()
        if not name:
            self.status_label.text = "Enter a folder name"
            return
        loop = self._ensure_loop()
        new_path = _join_path(self._current_path, name)
        self.status_label.text = "Creating folder..."
        self._file_ctrl.mkdir(
            new_path,
            on_result=lambda: loop.call_soon_threadsafe(self._on_mkdir_done, name) if loop else self._on_mkdir_done(name),
            on_error=lambda msg: loop.call_soon_threadsafe(self._on_list_error, msg) if loop else self._on_list_error(msg),
        )

    def _on_mkdir_done(self, name: str) -> None:
        self._mkdir_input.value = ""
        self.status_label.text = f"Folder '{name}' created"
        self.status_label.style.color = COLOR_SUCCESS
        self.list_current_directory()

    def _handle_upload(self, widget=None) -> None:
        if not self._file_ctrl:
            return

        picker = getattr(self._controllers, "general_file_picker", None)
        if not picker:
            self.status_label.text = "File picker not available"
            return

        picker.pick_any_file(self._on_file_picked)

    def _on_file_picked(self, file_info) -> None:
        if file_info is None:
            return

        uri = file_info["uri"]
        name = file_info["name"]
        size = file_info["size"]
        remote_path = _join_path(self._current_path, name)

        if size == 0:
            self.status_label.text = f"File '{name}' is empty, skipping"
            return

        loop = self._ensure_loop()

        def do_upload():
            self.status_label.text = f"Uploading {name}..."
            self._uploading = True
            self._update_buttons()
            self._file_ctrl.upload_file(
                uri,
                remote_path,
                size,
                on_progress=lambda c, t: loop.call_soon_threadsafe(self._on_upload_progress, c, t) if loop else self._on_upload_progress(c, t),
                on_result=lambda: loop.call_soon_threadsafe(self._on_upload_done) if loop else self._on_upload_done(),
                on_error=lambda msg: loop.call_soon_threadsafe(self._on_upload_error, msg) if loop else self._on_upload_error(msg),
            )

        self._file_ctrl.check_exists(
            remote_path,
            on_result=lambda exists: loop.call_soon_threadsafe(self._on_check_exists_result, exists, name, do_upload) if loop else self._on_check_exists_result(exists, name, do_upload),
            on_error=lambda msg: loop.call_soon_threadsafe(do_upload) if loop else do_upload(),
        )

    def _on_check_exists_result(self, exists: bool, name: str, do_upload) -> None:
        if not exists:
            do_upload()
            return

        def on_question(result):
            if result:
                do_upload()

        try:
            dialog = toga.QuestionDialog(
                title="Overwrite?",
                message=f"'{name}' already exists. Overwrite?",
                on_result=on_question,
            )
            from toga import App as TogaApp
            app = TogaApp.app
            if app and hasattr(app, "main_window") and app.main_window:
                app.main_window.dialog(dialog)
        except Exception:
            do_upload()

    def _on_upload_progress(self, current: int, total: int) -> None:
        pct = int(current / total * 100) if total > 0 else 0
        self.status_label.text = f"Uploading... {pct}% ({_format_size(current)} / {_format_size(total)})"

    def _on_upload_done(self) -> None:
        self._uploading = False
        self.status_label.text = "Upload complete"
        self.status_label.style.color = COLOR_SUCCESS
        self._update_buttons()
        self.list_current_directory()

    def _on_upload_error(self, message: str) -> None:
        self._uploading = False
        self.status_label.text = f"Upload failed: {message}"
        self.status_label.style.color = COLOR_ERROR
        self._update_buttons()

    def _handle_download(self, widget=None) -> None:
        if not self._file_ctrl or not self._selected_file:
            return
        if self._selected_file["is_dir"]:
            self.status_label.text = "Cannot download a directory"
            return

        name = self._selected_file["name"]
        remote_path = _join_path(self._current_path, name)

        from toga import App as TogaApp
        app = TogaApp.app
        watch_dir = str(get_download_write_dir(app))

        local_path = os.path.join(watch_dir, name)
        if os.path.exists(local_path):
            def on_overwrite(result):
                if result:
                    self._do_start_download(remote_path, watch_dir)
            try:
                dialog = toga.QuestionDialog(
                    title="Overwrite?",
                    message=(
                        f"'{name}' already exists in Downloads/{DOWNLOAD_FOLDER_NAME}. Overwrite?"
                    ),
                    on_result=on_overwrite,
                )
                if app and hasattr(app, "main_window") and app.main_window:
                    app.main_window.dialog(dialog)
                else:
                    self._do_start_download(remote_path, watch_dir)
            except Exception:
                self._do_start_download(remote_path, watch_dir)
        else:
            self._do_start_download(remote_path, watch_dir)

    def _do_start_download(self, remote_path: str, watch_dir: str) -> None:
        loop = self._ensure_loop()
        self.status_label.text = "Downloading..."
        self._update_buttons()
        self._file_ctrl.download_file(
            remote_path,
            watch_dir,
            on_progress=lambda c, t: loop.call_soon_threadsafe(self._on_download_progress, c, t) if loop else self._on_download_progress(c, t),
            on_result=lambda lp, s: loop.call_soon_threadsafe(self._on_download_done, lp, s) if loop else self._on_download_done(lp, s),
            on_error=lambda msg: loop.call_soon_threadsafe(self._on_download_error, msg) if loop else self._on_download_error(msg),
        )

    def _on_download_progress(self, current: int, total: int) -> None:
        pct = int(current / total * 100) if total > 0 else 0
        self.status_label.text = f"Downloading... {pct}% ({_format_size(current)} / {_format_size(total)})"

    def _on_download_done(self, local_path: str, size: int) -> None:
        from toga import App as TogaApp

        app = TogaApp.app
        location = get_saved_location_message(app, local_path) if app else local_path
        self.status_label.text = f"Saved to {location}"
        self.status_label.style.color = COLOR_SUCCESS
        self._update_buttons()

    def _on_download_error(self, message: str) -> None:
        self.status_label.text = f"Download failed: {message}"
        self.status_label.style.color = COLOR_ERROR
        self._update_buttons()

    def _handle_delete(self, widget=None) -> None:
        if not self._file_ctrl or not self._selected_file:
            return

        name = self._selected_file["name"]
        path = _join_path(self._current_path, name)
        is_dir = self._selected_file["is_dir"]
        label = f"folder '{name}'" if is_dir else f"'{name}'"

        def on_confirm(result):
            if not result:
                return
            loop = self._ensure_loop()
            self.status_label.text = f"Deleting {label}..."
            self._file_ctrl.delete_file(
                path,
                on_result=lambda: loop.call_soon_threadsafe(self._on_delete_done, name) if loop else self._on_delete_done(name),
                on_error=lambda msg: loop.call_soon_threadsafe(self._on_list_error, msg) if loop else self._on_list_error(msg),
            )

        try:
            dialog = toga.QuestionDialog(
                title="Confirm Delete",
                message=f"Delete {label}?",
                on_result=on_confirm,
            )
            from toga import App as TogaApp
            app = TogaApp.app
            if app and hasattr(app, "main_window") and app.main_window:
                app.main_window.dialog(dialog)
        except Exception:
            pass

    def _on_delete_done(self, name: str) -> None:
        self.status_label.text = f"Deleted '{name}'"
        self.status_label.style.color = COLOR_SUCCESS
        self.list_current_directory()

    def _navigate_to(self, target: str, absolute: bool = False) -> None:
        if absolute:
            self._current_path = target
        else:
            self._current_path = _join_path(self._current_path, target)
        self._set_path_label(self._current_path)
        self.list_current_directory()

    def _set_path_label(self, path: str) -> None:
        self.path_label.text = _truncate_path(path)

    def _update_buttons(self) -> None:
        is_file = self._selected_file and not self._selected_file["is_dir"]
        uploading = getattr(self, "_uploading", False)

        self.download_btn.enabled = bool(is_file and not uploading)
        self.delete_btn.enabled = bool(self._selected_file is not None and not uploading)
        self.upload_btn.enabled = not uploading


def _row_name(row) -> str:
    title = row.title if hasattr(row, "title") else row["title"]
    if title.startswith(_DIR_PREFIX):
        return title[len(_DIR_PREFIX):]
    return title


def _truncate_path(path: str, max_len: int = _MAX_PATH_DISPLAY) -> str:
    if len(path) <= max_len:
        return path
    return "..." + path[-(max_len - 3):]


def _join_path(base: str, name: str) -> str:
    if base == "/":
        return "/" + name
    return base.rstrip("/") + "/" + name


def _format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"
