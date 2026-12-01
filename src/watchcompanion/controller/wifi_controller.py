from __future__ import annotations

import logging
import threading

from ..ble.characteristics import wifi_config_char
from ..ble.connection_manager import BleConnectionError

logger = logging.getLogger(__name__)


class WifiController:
    def __init__(self, ble_manager, connection_controller):
        self._ble = ble_manager
        self._connection = connection_controller
        self._on_result = None
        self._on_error = None

    def set_callbacks(self, *, on_result, on_error) -> None:
        self._on_result = on_result
        self._on_error = on_error

    def send_credentials(self, ssid: str, password: str) -> None:
        char = self._connection.get_characteristic("wifi_config")
        if char is None:
            self._notify_error("Watch not connected")
            return
        payload = wifi_config_char.encode_credentials(ssid, password)
        thread = threading.Thread(
            target=self._do_send, args=(char, payload), daemon=True
        )
        thread.start()

    def _do_send(self, characteristic, payload: bytes) -> None:
        try:
            self._ble.write_characteristic(
                characteristic, payload, write_type="default"
            )
            if self._on_result:
                self._on_result(True)
        except BleConnectionError as exc:
            self._notify_error(str(exc))
        except Exception as exc:
            self._notify_error(f"Failed to send WiFi credentials: {exc}")

    def _notify_error(self, message: str) -> None:
        if self._on_error:
            self._on_error(message)
