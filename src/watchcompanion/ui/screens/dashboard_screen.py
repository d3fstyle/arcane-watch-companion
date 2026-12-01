from __future__ import annotations

import logging

import toga
from toga.style import Pack
from toga.style.pack import CENTER, COLUMN

from ..theme import (
    COLOR_ERROR,
    COLOR_SUCCESS,
    PADDING_LARGE,
    PADDING_MEDIUM,
    PADDING_SMALL,
    PADDING_XS,
    pack_body,
    pack_input,
    pack_muted,
    pack_primary_button,
    pack_screen_content,
    pack_secondary_button,
    pack_section,
    pack_section_title,
    pack_title,
)
from ..widgets.device_selector import DeviceSelector
from ..widgets.connection_badge import ConnectionBadge

logger = logging.getLogger(__name__)


class DashboardScreen(toga.Box):
    def __init__(self, controllers, style=None, **kwargs):
        super().__init__(style=style or pack_screen_content(), **kwargs)
        self._controllers = controllers
        self._build_ui()

    def _build_ui(self) -> None:
        content = toga.Box(style=Pack(direction=COLUMN, flex=1, alignment=CENTER))

        content.add(toga.Label("Watch Companion", style=pack_title()))

        self.status_label = toga.Label(
            "Select a smartwatch to begin",
            style=pack_body(text_align=CENTER, padding_top=PADDING_XS),
        )
        content.add(self.status_label)

        self.connection_badge = ConnectionBadge(
            style=Pack(padding_top=PADDING_MEDIUM)
        )
        content.add(self.connection_badge)

        device_section = toga.Box(style=pack_section())
        device_section.add(toga.Label("Device", style=pack_section_title()))
        self.device_selector = DeviceSelector(
            on_select=self._handle_device_selected,
            on_reset=self._handle_device_reset,
            on_refresh=self.refresh_devices,
        )
        device_section.add(self.device_selector)
        content.add(device_section)

        connect_section = toga.Box(style=pack_section())
        connect_section.add(toga.Label("Connection", style=pack_section_title()))
        self.connect_button = toga.Button(
            "Connect to Watch",
            on_press=self._handle_connect,
            enabled=False,
            style=pack_primary_button(),
        )
        connect_section.add(self.connect_button)

        self.sync_button = toga.Button(
            "Sync Time",
            on_press=self._handle_sync_time,
            style=pack_secondary_button(padding_top=PADDING_SMALL),
            enabled=False,
        )
        connect_section.add(self.sync_button)
        content.add(connect_section)

        notif_section = toga.Box(style=pack_section())
        notif_section.add(toga.Label("Send Test Notification", style=pack_section_title()))

        self.notif_app_input = toga.TextInput(
            placeholder="App (e.g. whatsapp)",
            value="test",
            style=pack_input(),
        )
        notif_section.add(self.notif_app_input)

        self.notif_title_input = toga.TextInput(
            placeholder="Title",
            value="Test",
            style=pack_input(padding_top=PADDING_XS),
        )
        notif_section.add(self.notif_title_input)

        self.notif_text_input = toga.TextInput(
            placeholder="Notification text...",
            style=pack_input(padding_top=PADDING_XS),
        )
        notif_section.add(self.notif_text_input)

        self.send_notif_button = toga.Button(
            "Send Notification",
            on_press=self._handle_send_notification,
            style=pack_primary_button(padding_top=PADDING_SMALL),
            enabled=False,
        )
        notif_section.add(self.send_notif_button)
        content.add(notif_section)

        wifi_section = toga.Box(style=pack_section())
        wifi_section.add(toga.Label("Send WiFi to Watch", style=pack_section_title()))

        self.wifi_status_label = toga.Label(
            "Phone WiFi: checking...",
            style=pack_muted(text_align=CENTER, padding_bottom=PADDING_XS),
        )
        wifi_section.add(self.wifi_status_label)

        self.wifi_ssid_input = toga.TextInput(
            placeholder="WiFi SSID (network name)",
            style=pack_input(),
        )
        wifi_section.add(self.wifi_ssid_input)

        self.wifi_password_input = toga.PasswordInput(
            placeholder="WiFi password",
            style=pack_input(padding_top=PADDING_XS),
        )
        wifi_section.add(self.wifi_password_input)

        creds_btn_row = toga.Box(style=Pack(direction=COLUMN, padding_top=PADDING_XS))
        self.use_phone_wifi_button = toga.Button(
            "Fill SSID from phone",
            on_press=self._handle_use_phone_wifi,
            style=pack_secondary_button(),
        )
        creds_btn_row.add(self.use_phone_wifi_button)

        self.save_wifi_button = toga.Button(
            "Save WiFi credentials",
            on_press=self._handle_save_wifi_credentials,
            style=pack_secondary_button(padding_top=PADDING_XS),
        )
        creds_btn_row.add(self.save_wifi_button)
        wifi_section.add(creds_btn_row)

        self.send_wifi_button = toga.Button(
            "Send WiFi to Watch",
            on_press=self._handle_send_wifi,
            style=pack_primary_button(padding_top=PADDING_SMALL),
            enabled=False,
        )
        wifi_section.add(self.send_wifi_button)
        content.add(wifi_section)

        self.last_sync_label = toga.Label(
            "Last sync: never",
            style=pack_muted(
                text_align=CENTER,
                padding_top=PADDING_MEDIUM,
                padding_bottom=PADDING_LARGE,
            ),
        )
        content.add(self.last_sync_label)

        self.add(content)
        self._selected_device = None
        self._current_wifi_ssid = None
        self._current_wifi_freq = None

    def populate_devices(self, devices) -> None:
        self.device_selector.populate(devices)

    def refresh_devices(self) -> None:
        try:
            devices = self._controllers.connection.get_paired_devices()
            self.populate_devices(devices)
            if devices:
                self.status_label.text = f"Found {len(devices)} device(s)"
            else:
                self.status_label.text = "No paired devices detected"
        except Exception as exc:
            logger.exception("Failed to refresh devices")
            self.show_error(str(exc))

    def on_connection_state_changed(self, state) -> None:
        from ...models.device import ConnectionState
        if state == ConnectionState.CONNECTED:
            self.connection_badge.set_connected()
            self.status_label.text = "Connected to watch"
            self.sync_button.enabled = True
            self.send_notif_button.enabled = True
            self._update_wifi_button()
        elif state == ConnectionState.CONNECTING:
            self.connection_badge.set_connecting()
            self.status_label.text = "Connecting..."
            self.connect_button.enabled = False
        elif state == ConnectionState.DISCONNECTED:
            self.connection_badge.set_disconnected()
            self.status_label.text = "Disconnected"
            self.connect_button.enabled = bool(self._selected_device)
            self.sync_button.enabled = False
            self.send_notif_button.enabled = False
            self.send_wifi_button.enabled = False
        elif state == ConnectionState.DISCONNECTING:
            self.connection_badge.set_disconnected()
            self.status_label.text = "Disconnecting..."
            self.sync_button.enabled = False
            self.send_notif_button.enabled = False
            self.send_wifi_button.enabled = False

    def on_sync_result(self, success: bool) -> None:
        if success:
            self.status_label.text = "Time synced successfully"
            from datetime import datetime
            self.last_sync_label.text = f"Last sync: {datetime.now():%Y-%m-%d %H:%M:%S}"
        else:
            self.status_label.text = "Time sync failed (watch responded with error)"

    def on_notification_result(self, success: bool) -> None:
        if success:
            self.status_label.text = "Notification sent"
        else:
            self.status_label.text = "Notification delivery failed"

    def show_error(self, message: str) -> None:
        self.status_label.text = f"Error: {message}"

    def select_device(self, device) -> None:
        self._selected_device = device
        self.device_selector.select_device(device)
        label = device.label() if hasattr(device, "label") else str(device)
        self.status_label.text = f"Selected {label}"
        self.connect_button.enabled = True

    def _handle_device_selected(self, device) -> None:
        self.select_device(device)

    def _handle_device_reset(self) -> None:
        self._selected_device = None
        self.status_label.text = "Select a smartwatch"
        self.connect_button.enabled = False
        self.sync_button.enabled = False
        self.send_notif_button.enabled = False
        self.send_wifi_button.enabled = False
        items = self.device_selector.selector.items
        if items:
            self.device_selector.selector.value = items[0]
        if self._controllers.preferences:
            self._controllers.preferences.clear_default()

    def _handle_connect(self, widget) -> None:
        if self._selected_device:
            self._controllers.connection.connect(self._selected_device)

    def _handle_sync_time(self, widget) -> None:
        self._controllers.time_sync.sync_time()

    def _handle_send_notification(self, widget) -> None:
        app = self.notif_app_input.value.strip() or "test"
        title = self.notif_title_input.value.strip() or "Test"
        text = self.notif_text_input.value.strip()
        if not text:
            self.status_label.text = "Enter notification text"
            return
        self._controllers.notification.send_notification(app, title, text)

    def on_wifi_info_updated(self, ssid: str | None, freq_mhz: int | None) -> None:
        self._current_wifi_ssid = ssid
        self._current_wifi_freq = freq_mhz
        if ssid is None:
            self.wifi_status_label.text = "Phone WiFi: not connected (manual SSID OK)"
            self.wifi_status_label.style.color = None
        elif freq_mhz is not None and 2400 <= freq_mhz <= 2500:
            self.wifi_status_label.text = f"Phone WiFi: {ssid} (2.4GHz — good for watch)"
            self.wifi_status_label.style.color = COLOR_SUCCESS
        else:
            band = f"{freq_mhz}MHz" if freq_mhz else "unknown band"
            self.wifi_status_label.text = f"Phone WiFi: {ssid} ({band}) — watch needs 2.4GHz"
            self.wifi_status_label.style.color = COLOR_ERROR
        self._update_wifi_button()

    def _update_wifi_button(self) -> None:
        from ...models.device import ConnectionState

        ssid = self.wifi_ssid_input.value.strip()
        self.send_wifi_button.enabled = (
            self._controllers.connection.state == ConnectionState.CONNECTED
            and bool(ssid)
        )

    def on_wifi_credentials_sent(self, success: bool) -> None:
        if success:
            self.status_label.text = "WiFi credentials sent to watch"
            ssid = self.wifi_ssid_input.value.strip()
            password = self.wifi_password_input.value
            if ssid:
                self._controllers.preferences.save_wifi_credentials(ssid, password)
        else:
            self.status_label.text = "Failed to send WiFi credentials"

    def on_wifi_error(self, message: str) -> None:
        self.status_label.text = f"WiFi error: {message}"

    def _handle_use_phone_wifi(self, widget) -> None:
        if not self._current_wifi_ssid:
            self.status_label.text = "Phone is not connected to WiFi"
            return
        self.wifi_ssid_input.value = self._current_wifi_ssid
        self.status_label.text = f"SSID set to '{self._current_wifi_ssid}'"
        self._update_wifi_button()

    def _handle_save_wifi_credentials(self, widget) -> None:
        ssid = self.wifi_ssid_input.value.strip()
        password = self.wifi_password_input.value
        if not ssid:
            self.status_label.text = "Enter a WiFi SSID first"
            return
        self._controllers.preferences.save_wifi_credentials(ssid, password)
        self.status_label.text = "WiFi credentials saved on phone"
        self._update_wifi_button()

    def _handle_send_wifi(self, widget) -> None:
        ssid = self.wifi_ssid_input.value.strip()
        password = self.wifi_password_input.value
        if not ssid:
            self.status_label.text = "Enter a WiFi SSID"
            return
        self._controllers.wifi.send_credentials(ssid, password)
        self.status_label.text = f"Sending WiFi '{ssid}' to watch..."
