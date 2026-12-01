from __future__ import annotations

import logging
import threading
from datetime import datetime

from ..ble.characteristics import time_sync_char
from ..ble.connection_manager import BleConnectionError
from ..ble.constants import TIME_SYNC_CHAR_UUID

logger = logging.getLogger(__name__)


class TimeSyncController:
    def __init__(self, ble_manager, connection_controller):
        self._ble = ble_manager
        self._connection = connection_controller
        self._on_result = None
        self._on_error = None

    def set_callbacks(self, *, on_result, on_error) -> None:
        self._on_result = on_result
        self._on_error = on_error

    def sync_time(self) -> None:
        char = self._connection.get_characteristic("time_sync")
        if char is None:
            self._notify_error("Watch BLE not connected")
            return
        thread = threading.Thread(target=self._do_sync, args=(char,), daemon=True)
        thread.start()

    def _do_sync(self, characteristic) -> None:
        try:
            payload = time_sync_char.encode_payload()
            self._ble.write_characteristic(characteristic, payload)

            _uuid, raw = self._ble.wait_for_notification(
                uuid_filter=TIME_SYNC_CHAR_UUID
            )
            success = time_sync_char.decode_response(raw)

            if self._on_result:
                self._on_result(success)
        except BleConnectionError as exc:
            self._notify_error(str(exc))
        except Exception as exc:
            self._notify_error(f"Time sync failed: {exc}")

    def _notify_error(self, message: str) -> None:
        if self._on_error:
            self._on_error(message)
