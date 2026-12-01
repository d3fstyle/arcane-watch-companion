from __future__ import annotations

import logging
import threading

import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

from ..theme import (
    COLOR_ERROR,
    COLOR_SUCCESS,
    PADDING_MEDIUM,
    pack_body,
    pack_muted,
    pack_primary_button,
    pack_screen_content,
    pack_secondary_button,
    pack_section,
    pack_section_title,
)

logger = logging.getLogger(__name__)


class BabyMonitorScreen(toga.Box):
    def __init__(self, controllers, style=None, **kwargs):
        super().__init__(style=style or pack_screen_content(), **kwargs)
        self._controllers = controllers
        self._mode = "back"
        self._build_ui()

    def _build_ui(self) -> None:
        content = toga.Box(style=Pack(direction=COLUMN, flex=1))

        content.add(toga.Label("Baby Monitor", style=pack_section_title()))
        content.add(
            toga.Label(
                "WiFi-only: phone streams camera to watch. "
                "Watch WiFi: SD /babymonitor/config.cfg, companion app, or hotspot.",
                style=pack_muted(),
            )
        )

        self.status_label = toga.Label("Idle", style=pack_body())
        content.add(self.status_label)

        mode_section = toga.Box(style=pack_section())
        mode_section.add(toga.Label("Camera", style=pack_section_title()))
        self.front_camera_toggle = toga.Switch(
            "Use front camera",
            value=False,
            on_change=self._on_camera_toggle,
        )
        mode_section.add(self.front_camera_toggle)
        content.add(mode_section)

        btn_row = toga.Box(style=Pack(direction=ROW, padding_top=PADDING_MEDIUM))
        self.start_button = toga.Button(
            "Start",
            on_press=self._handle_start,
            style=pack_primary_button(),
        )
        self.stop_button = toga.Button(
            "Stop",
            on_press=self._handle_stop,
            enabled=False,
            style=pack_secondary_button(),
        )
        btn_row.add(self.start_button)
        btn_row.add(self.stop_button)
        content.add(btn_row)

        net_section = toga.Box(style=pack_section())
        net_section.add(toga.Label("Network", style=pack_section_title()))
        self.network_label = toga.Label(
            "Uses phone WiFi or hotspot (2.4 GHz). Watch must have matching credentials.",
            style=pack_muted(),
        )
        net_section.add(self.network_label)
        self.phone_ip_label = toga.Label("Phone IP: —", style=pack_body())
        net_section.add(self.phone_ip_label)
        content.add(net_section)

        self.add(content)

    def _on_camera_toggle(self, widget) -> None:
        self._mode = "front" if widget.value else "back"

    def _handle_start(self, widget) -> None:
        self._request_permissions_then(self._do_start)

    def _handle_stop(self, widget) -> None:
        bm = self._controllers.baby_monitor
        threading.Thread(target=bm.stop, daemon=True).start()

    def _do_start(self) -> None:
        bm = self._controllers.baby_monitor
        try:
            bm.start(self._mode)
        except Exception as exc:
            logger.exception("Failed to start baby monitor")
            self.on_error(str(exc))

    def _request_permissions_then(self, callback) -> None:
        import os

        if not os.environ.get("ANDROID_ROOT"):
            threading.Thread(target=callback, daemon=True).start()
            return
        try:
            from ...android.permissions import request_babymonitor_permissions

            request_babymonitor_permissions(
                lambda perms, results: threading.Thread(target=callback, daemon=True).start()
            )
        except Exception:
            threading.Thread(target=callback, daemon=True).start()

    def on_status_updated(self, text: str) -> None:
        self.status_label.text = text
        active = self._controllers.baby_monitor.session.active
        self.start_button.enabled = not active
        self.stop_button.enabled = active
        if active:
            self.status_label.style.color = COLOR_SUCCESS
            ip = self._controllers.baby_monitor.session.phone_ip
            port = self._controllers.baby_monitor.session.port
            self.phone_ip_label.text = f"Phone IP: http://{ip}:{port}/"
        else:
            self.status_label.style.color = None
            self.phone_ip_label.text = "Phone IP: —"

    def on_error(self, message: str) -> None:
        self.status_label.text = f"Error: {message}"
        self.status_label.style.color = COLOR_ERROR
