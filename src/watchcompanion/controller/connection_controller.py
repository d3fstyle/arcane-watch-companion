from __future__ import annotations

import logging
import threading
import time

from ..ble.constants import (
    FILE_DATA_CHAR_UUID,
    NOTIFICATION_CHAR_UUID,
    SERVICE_UUID,
    TIME_SYNC_CHAR_UUID,
    WATCH_COMMANDS_CHAR_UUID,
)
from ..ble.connection_manager import BleConnectionManager, BleConnectionError
from ..models.device import ConnectionState, PairedDevice

logger = logging.getLogger(__name__)


class ConnectionController:
    def __init__(self, ble_manager: BleConnectionManager):
        self._ble = ble_manager
        self._state = ConnectionState.DISCONNECTED
        self._device: PairedDevice | None = None
        self._characteristics: dict[str, object] = {}
        self._on_state_change = None
        self._on_error = None
        self._on_devices_changed = None
        self._reconnect_enabled = False
        self._reconnect_thread: threading.Thread | None = None
        self._intentional_disconnect = False
        self._ble.set_disconnect_callback(self._on_unexpected_disconnect)

    @property
    def state(self) -> ConnectionState:
        return self._state

    @property
    def device(self) -> PairedDevice | None:
        return self._device

    def set_callbacks(self, *, on_state_change, on_error, on_devices_changed) -> None:
        self._on_state_change = on_state_change
        self._on_error = on_error
        self._on_devices_changed = on_devices_changed

    def get_paired_devices(self) -> list[PairedDevice]:
        try:
            from ..android.ble_bridge import get_bluetooth_adapter
            adapter = get_bluetooth_adapter()
            bonded = adapter.getBondedDevices()
            if bonded is None or bonded.isEmpty():
                return []

            devices = []
            for d in bonded.toArray():
                address = _safe_get(d.getAddress)
                name = _safe_get(d.getName)
                if address:
                    devices.append(PairedDevice(address=address, name=name))
            devices.sort(key=lambda x: (x.name or x.address).lower())
            return devices
        except Exception as exc:
            logger.exception("Failed to list paired devices")
            raise BleConnectionError(str(exc)) from exc

    def connect(self, device: PairedDevice) -> None:
        self._intentional_disconnect = False
        self._reconnect_enabled = True
        self._device = device
        self._set_state(ConnectionState.CONNECTING)
        thread = threading.Thread(target=self._do_connect, daemon=True)
        thread.start()

    def _do_connect(self, *, auto_connect: bool = False) -> None:
        try:
            self._ble.connect(self._device.address, auto_connect=auto_connect)
            self._ble.request_mtu()
            self._ble.discover_services()

            from ..ble.characteristics import (
                time_sync_char,
                watch_commands_char,
                notification_char,
                wifi_config_char,
                file_char,
            )

            self._characteristics = {
                "time_sync": self._ble.get_characteristic(
                    SERVICE_UUID, time_sync_char.uuid()
                ),
                "watch_commands": self._ble.get_characteristic(
                    SERVICE_UUID, watch_commands_char.uuid()
                ),
                "notification": self._ble.get_characteristic(
                    SERVICE_UUID, notification_char.uuid()
                ),
                "wifi_config": self._ble.get_characteristic(
                    SERVICE_UUID, wifi_config_char.uuid()
                ),
                "file_control": self._ble.get_characteristic(
                    SERVICE_UUID, file_char.uuid()
                ),
                "file_data": self._ble.get_characteristic(
                    SERVICE_UUID, FILE_DATA_CHAR_UUID
                ),
            }

            self._enable_core_notifications()
            self._ble.request_connection_priority("low_power")
            self._start_foreground_service()
            self._set_state(ConnectionState.CONNECTED)
        except BleConnectionError as exc:
            self._characteristics = {}
            if not auto_connect:
                self._device = None
                self._set_state(ConnectionState.DISCONNECTED)
                self._notify_error(str(exc))
            else:
                self._set_state(ConnectionState.DISCONNECTED)
                self._schedule_reconnect()
        except Exception as exc:
            self._characteristics = {}
            if not auto_connect:
                self._device = None
                self._set_state(ConnectionState.DISCONNECTED)
                self._notify_error(f"Connection failed: {exc}")
            else:
                self._set_state(ConnectionState.DISCONNECTED)
                self._schedule_reconnect()

    def _enable_core_notifications(self) -> None:
        for name, uuid in (
            ("notification", NOTIFICATION_CHAR_UUID),
            ("watch_commands", WATCH_COMMANDS_CHAR_UUID),
            ("time_sync", TIME_SYNC_CHAR_UUID),
        ):
            char = self._characteristics.get(name)
            if char is None:
                continue
            try:
                self._ble.enable_notifications(char)
                logger.info("Enabled notifications for %s (%s)", name, uuid)
            except Exception:
                logger.exception("Failed enabling notifications for %s", name)

    def disconnect(self) -> None:
        self._intentional_disconnect = True
        self._reconnect_enabled = False
        self._set_state(ConnectionState.DISCONNECTING)
        self._stop_foreground_service()
        self._ble.disconnect()
        self._device = None
        self._characteristics = {}
        self._set_state(ConnectionState.DISCONNECTED)

    def request_high_priority(self) -> None:
        self._ble.request_connection_priority("high")

    def request_low_power(self) -> None:
        self._ble.request_connection_priority("low_power")

    def get_characteristic(self, name: str):
        return self._characteristics.get(name)

    def _on_unexpected_disconnect(self) -> None:
        if self._intentional_disconnect:
            return
        logger.warning("Watch BLE link dropped unexpectedly")
        self._characteristics = {}
        self._stop_foreground_service()
        self._set_state(ConnectionState.DISCONNECTED)
        self._schedule_reconnect()

    def _schedule_reconnect(self) -> None:
        if not self._reconnect_enabled or self._device is None:
            return
        if self._reconnect_thread and self._reconnect_thread.is_alive():
            return

        def _worker() -> None:
            delay_s = 2.0
            while self._reconnect_enabled and self._device is not None:
                if self._state == ConnectionState.CONNECTED:
                    return
                logger.info("Reconnecting to watch in %.1fs...", delay_s)
                time.sleep(delay_s)
                if not self._reconnect_enabled or self._device is None:
                    return
                if self._state in (ConnectionState.CONNECTING, ConnectionState.CONNECTED):
                    return
                self._set_state(ConnectionState.CONNECTING)
                self._do_connect(auto_connect=True)
                if self._state == ConnectionState.CONNECTED:
                    return
                delay_s = min(delay_s * 1.5, 30.0)

        self._reconnect_thread = threading.Thread(target=_worker, daemon=True)
        self._reconnect_thread.start()

    @staticmethod
    def _start_foreground_service() -> None:
        try:
            from ..android.ble_foreground import start_ble_foreground_service

            start_ble_foreground_service()
        except Exception:
            logger.exception("Unable to start BLE foreground service")

    @staticmethod
    def _stop_foreground_service() -> None:
        try:
            from ..android.ble_foreground import stop_ble_foreground_service

            stop_ble_foreground_service()
        except Exception:
            logger.exception("Unable to stop BLE foreground service")

    def _set_state(self, state: ConnectionState) -> None:
        self._state = state
        if self._on_state_change:
            self._on_state_change(state)

    def _notify_error(self, message: str) -> None:
        if self._on_error:
            self._on_error(message)


def _safe_get(getter) -> str | None:
    try:
        v = getter()
        return str(v) if v is not None else None
    except Exception:
        return None
