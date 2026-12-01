from __future__ import annotations

import logging

import toga
from toga.style import Pack
from toga.style.pack import CENTER, COLUMN

from ..theme import (
    PADDING_LARGE,
    PADDING_SMALL,
    pack_muted,
    pack_primary_button,
    pack_screen_content,
    pack_secondary_button,
    pack_section,
    pack_section_title,
    pack_title,
)

logger = logging.getLogger(__name__)


class SettingsScreen(toga.Box):
    def __init__(self, controllers, style=None, **kwargs):
        super().__init__(style=style or pack_screen_content(), **kwargs)
        self._controllers = controllers
        self._build_ui()

    def _build_ui(self) -> None:
        content = toga.Box(style=Pack(direction=COLUMN, flex=1, alignment=CENTER))

        content.add(toga.Label("Settings", style=pack_title()))

        notif_section = toga.Box(style=pack_section())
        notif_section.add(
            toga.Label("Notification Mirroring", style=pack_section_title())
        )
        self.notification_access_label = toga.Label(
            "Notification access: unknown",
            style=pack_muted(text_align=CENTER),
        )
        notif_section.add(self.notification_access_label)
        self.notification_access_btn = toga.Button(
            "Open notification access settings",
            on_press=self._handle_open_notification_access,
            style=pack_primary_button(padding_top=PADDING_SMALL),
        )
        notif_section.add(self.notification_access_btn)
        self.refresh_notification_access_btn = toga.Button(
            "Refresh access status",
            on_press=self._handle_refresh_notification_access,
            style=pack_secondary_button(padding_top=PADDING_SMALL),
        )
        notif_section.add(self.refresh_notification_access_btn)
        content.add(notif_section)

        locate_section = toga.Box(style=pack_section())
        locate_section.add(toga.Label("Phone Locate Sound", style=pack_section_title()))

        self.locate_sound_label = toga.Label(
            "Not selected",
            style=pack_muted(text_align=CENTER),
        )
        locate_section.add(self.locate_sound_label)

        self.select_sound_btn = toga.Button(
            "Select MP3",
            on_press=self._handle_select_sound,
            style=pack_primary_button(padding_top=PADDING_SMALL),
        )
        locate_section.add(self.select_sound_btn)
        content.add(locate_section)

        info_section = toga.Box(style=pack_section())
        info_section.add(toga.Label("About", style=pack_section_title()))

        self.info_label = toga.Label(
            "Watch Companion v2\nBLE bridge for ESP32-S3 smartwatch",
            style=pack_muted(text_align=CENTER, padding_top=PADDING_SMALL),
        )
        info_section.add(self.info_label)
        content.add(info_section)

        debug_section = toga.Box(style=pack_section())
        debug_section.add(toga.Label("Debug", style=pack_section_title()))

        self.disconnect_btn = toga.Button(
            "Disconnect Watch",
            on_press=self._handle_disconnect,
            style=pack_secondary_button(padding_top=PADDING_SMALL),
        )
        debug_section.add(self.disconnect_btn)
        content.add(debug_section)

        content.add(toga.Box(style=Pack(padding_bottom=PADDING_LARGE)))

        self.add(content)

    def set_sound_label(self, text: str) -> None:
        self.locate_sound_label.text = text

    def set_notification_access_status(self, enabled: bool) -> None:
        if enabled:
            self.notification_access_label.text = "Notification access: enabled"
        else:
            self.notification_access_label.text = (
                "Notification access: disabled — enable Watch Companion in system settings"
            )

    def _handle_open_notification_access(self, widget) -> None:
        app = getattr(self._controllers, "app", None)
        if app is None:
            # Controllers dataclass may not expose the app; fall back via toga.
            import toga

            app = toga.App.app
        if app and hasattr(app, "open_notification_access_settings"):
            app.open_notification_access_settings()
        else:
            logger.warning("Notification access settings unavailable")

    def _handle_refresh_notification_access(self, widget) -> None:
        import toga

        app = toga.App.app
        if app and hasattr(app, "_refresh_notification_access_status"):
            app._refresh_notification_access_status()

    def _handle_select_sound(self, widget) -> None:
        picker = getattr(self._controllers, "file_picker", None)
        if picker:
            picker.pick_mp3(self._on_sound_selected)
        else:
            logger.warning("File picker not available")

    def _on_sound_selected(self, path) -> None:
        if path:
            from pathlib import Path
            self._controllers.locate.set_sound_path(str(path))
            self.locate_sound_label.text = Path(str(path)).name

    def _handle_disconnect(self, widget) -> None:
        self._controllers.connection.disconnect()
