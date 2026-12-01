from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

import toga

from .ble.connection_manager import BleConnectionManager
from .controller.connection_controller import ConnectionController
from .controller.time_sync_controller import TimeSyncController
from .controller.notification_controller import NotificationController
from .controller.command_controller import CommandController
from .controller.wifi_controller import WifiController
from .controller.file_controller import FileController
from .babymonitor.controller import BabyMonitorController
from .preferences import DevicePreferenceStore
from .services.locate_service import LocateService
from .services.sound_player import SoundPlayer, NullSoundPlayer
from .models.device import ConnectionState
from .ui.main_window import MainWindow

logger = logging.getLogger(__name__)


@dataclass
class AppControllers:
    connection: ConnectionController = field(default=None)
    time_sync: TimeSyncController = field(default=None)
    notification: NotificationController = field(default=None)
    command: CommandController = field(default=None)
    wifi: WifiController = field(default=None)
    file: FileController = field(default=None)
    baby_monitor: BabyMonitorController = field(default=None)
    locate: LocateService = field(default=None)
    file_picker: object = field(default=None)
    general_file_picker: object = field(default=None)
    preferences: DevicePreferenceStore = field(default=None)


class WatchCompanionApp(toga.App):
    def startup(self) -> None:
        if self._running_on_android():
            from .android.ui_patches import apply_android_ui_patches

            apply_android_ui_patches()
        self._ble = BleConnectionManager()
        self._controllers = AppControllers()
        self._build_controllers()
        self._window = MainWindow(self, self._controllers)
        self.main_window = self._window._window
        self._setup_callbacks()

    def _build_controllers(self) -> None:
        self._controllers.connection = ConnectionController(self._ble)
        self._controllers.time_sync = TimeSyncController(self._ble, self._controllers.connection)
        self._controllers.notification = NotificationController(self._ble, self._controllers.connection)
        self._controllers.command = CommandController(self._ble, self._controllers.connection)
        self._controllers.wifi = WifiController(self._ble, self._controllers.connection)
        self._controllers.file = FileController(self._ble, self._controllers.connection)
        self._controllers.baby_monitor = BabyMonitorController()

        sound_player = self._build_sound_player()
        store = DevicePreferenceStore(self.paths.config / "watch_device.json")
        self._controllers.preferences = store
        self._controllers.locate = LocateService(self, sound_player, store)

        self._controllers.file_picker = self._build_file_picker()

    def _build_sound_player(self):
        if self._running_on_android():
            try:
                return SoundPlayer(self)
            except Exception:
                logger.exception("Failed to create SoundPlayer")
        return NullSoundPlayer(self)

    def _build_file_picker(self):
        if not self._running_on_android():
            return None
        try:
            from .android.file_picker import AndroidMp3FilePicker, AndroidFilePicker
            self._controllers.general_file_picker = AndroidFilePicker(self)
            return AndroidMp3FilePicker(self)
        except Exception:
            logger.exception("Failed to create file picker")
            return None

    def _on_wifi_connection_state_changed(self, state) -> None:
        self._window.dashboard_screen.on_connection_state_changed(state)
        connected = state == ConnectionState.CONNECTED
        self._window.file_manager_screen.on_connection_state_changed(connected)
        if connected:
            self._controllers.command.start_listening()
            self._poll_wifi_info()
            self.loop.call_soon_threadsafe(self._window.refresh_files_if_visible)
            self._bind_notification_mirroring()
            dev = self._controllers.connection.device
            if dev:
                self._controllers.preferences.save_default(dev.address)
                if dev.name:
                    self._controllers.preferences.save_default_name(dev.name)
        elif state in (ConnectionState.DISCONNECTED, ConnectionState.DISCONNECTING):
            self._controllers.command.stop_listening()
            self._unbind_notification_mirroring()

    def _poll_wifi_info(self) -> None:
        if not self._running_on_android():
            return
        try:
            from .android.wifi_info import get_current_wifi_info
            info = get_current_wifi_info()
            if info:
                ssid, freq = info
                self.loop.call_soon_threadsafe(
                    self._window.dashboard_screen.on_wifi_info_updated, ssid, freq
                )
            else:
                self.loop.call_soon_threadsafe(
                    self._window.dashboard_screen.on_wifi_info_updated, None, None
                )
        except Exception:
            logger.exception("Failed to poll WiFi info")

    def _setup_callbacks(self) -> None:
        cc = self._controllers.connection
        ds = self._window.dashboard_screen
        ss = self._window.settings_screen
        loop = self.loop

        cc.set_callbacks(
            on_state_change=lambda s: loop.call_soon_threadsafe(
                self._on_wifi_connection_state_changed, s
            ),
            on_error=lambda msg: loop.call_soon_threadsafe(ds.show_error, msg),
            on_devices_changed=lambda devs: loop.call_soon_threadsafe(
                ds.populate_devices, devs
            ),
        )

        sync_c = self._controllers.time_sync
        sync_c.set_callbacks(
            on_result=lambda ok: loop.call_soon_threadsafe(ds.on_sync_result, ok),
            on_error=lambda msg: loop.call_soon_threadsafe(ds.show_error, msg),
        )

        notif_c = self._controllers.notification
        notif_c.set_callbacks(
            on_result=lambda ok: loop.call_soon_threadsafe(ds.on_notification_result, ok),
            on_error=lambda msg: loop.call_soon_threadsafe(ds.show_error, msg),
        )

        cmd_c = self._controllers.command
        cmd_c.set_callbacks(
            on_command_received=lambda text: loop.call_soon_threadsafe(
                self._handle_watch_command, text
            ),
            on_error=lambda msg: logger.error("Command error: %s", msg),
        )

        wifi_c = self._controllers.wifi
        wifi_c.set_callbacks(
            on_result=lambda ok: loop.call_soon_threadsafe(ds.on_wifi_credentials_sent, ok),
            on_error=lambda msg: loop.call_soon_threadsafe(ds.on_wifi_error, msg),
        )

        file_c = self._controllers.file
        file_c.set_callbacks(
            on_error=lambda msg: loop.call_soon_threadsafe(
                self._window.file_manager_screen._on_list_error, msg
            ),
        )

        bm_c = self._controllers.baby_monitor
        bms = self._window.baby_monitor_screen
        bm_c.set_callbacks(
            on_status=lambda text: loop.call_soon_threadsafe(bms.on_status_updated, text),
            on_error=lambda msg: loop.call_soon_threadsafe(bms.on_error, msg),
        )

        # Restore saved WiFi credentials if any
        saved_ssid = self._controllers.preferences.load_wifi_ssid()
        saved_pw = self._controllers.preferences.load_wifi_password()
        if saved_ssid:
            ds.wifi_ssid_input.value = saved_ssid
        if saved_pw:
            ds.wifi_password_input.value = saved_pw

        self._populate_devices()
        self._check_permissions()
        self._refresh_notification_access_status()

    def _bind_notification_mirroring(self) -> None:
        if not self._running_on_android():
            return
        try:
            from .android.notification_listener import set_notification_forwarder

            controller = self._controllers.notification

            def _forward(app: str, title: str, text: str) -> None:
                controller.send_notification(app, title, text, silent=True)

            set_notification_forwarder(_forward)
        except Exception:
            logger.exception("Failed to bind notification mirroring")

    def _unbind_notification_mirroring(self) -> None:
        if not self._running_on_android():
            return
        try:
            from .android.notification_listener import clear_notification_forwarder

            clear_notification_forwarder()
        except Exception:
            logger.exception("Failed to unbind notification mirroring")

    def _refresh_notification_access_status(self) -> None:
        if not self._running_on_android():
            return
        try:
            from .android.notification_listener import is_notification_access_enabled

            enabled = is_notification_access_enabled()
            self._window.settings_screen.set_notification_access_status(enabled)
        except Exception:
            logger.exception("Failed to refresh notification access status")

    def open_notification_access_settings(self) -> None:
        if not self._running_on_android():
            return
        try:
            from .android.notification_listener import open_notification_listener_settings

            open_notification_listener_settings()
        except Exception:
            logger.exception("Failed to open notification access settings")

    def _populate_devices(self) -> None:
        try:
            devices = self._controllers.connection.get_paired_devices()
            self._window.dashboard_screen.populate_devices(devices)
            self._restore_default_device(devices)
        except Exception as exc:
            logger.exception("Failed to list devices")
            self._window.dashboard_screen.show_error(str(exc))

    def _restore_default_device(self, devices) -> None:
        store = self._controllers.preferences
        saved_addr = store.load_default()
        if not saved_addr:
            return
        for d in devices:
            if d.address == saved_addr:
                self._window.dashboard_screen.select_device(d)
                break

    def _check_permissions(self) -> None:
        if not self._running_on_android():
            return
        try:
            from .android.permissions import needs_bluetooth_permissions, request_bluetooth_permissions, permissions_granted
            if needs_bluetooth_permissions():
                request_bluetooth_permissions(self._handle_permission_result)
        except Exception:
            logger.exception("Permission check failed")

    def _handle_permission_result(self, permissions: list, results: list) -> None:
        try:
            from .android.permissions import permissions_granted
            if permissions_granted(permissions, results):
                self._populate_devices()
            else:
                self._window.dashboard_screen.show_error("Bluetooth permission denied")
        except Exception:
            logger.exception("Permission result handling failed")

    def _handle_watch_command(self, text: str) -> None:
        logger.info("Watch command received: %s", text)
        if text == "CMD:LOCATE_PHONE":
            self._controllers.locate.handle_locate_request()
        else:
            self._controllers.command.parse_command(text)
        self._window.dashboard_screen.status_label.text = f"Cmd: {text[:40]}"

    @staticmethod
    def _running_on_android() -> bool:
        import os
        return os.environ.get("ANDROID_ROOT") is not None


def main() -> WatchCompanionApp:
    return WatchCompanionApp("Watch Companion", "com.example.watchcompanion")
