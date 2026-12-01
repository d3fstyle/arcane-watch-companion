from __future__ import annotations

import json
import logging
import threading
import time

from ..ble.characteristics import notification_char
from ..ble.connection_manager import BleConnectionError
from ..ble.constants import NOTIFICATION_CHAR_UUID

logger = logging.getLogger(__name__)


class NotificationController:
    def __init__(self, ble_manager, connection_controller):
        self._ble = ble_manager
        self._connection = connection_controller
        self._on_result = None
        self._on_error = None
        self._send_lock = threading.Lock()

    def set_callbacks(self, *, on_result, on_error) -> None:
        self._on_result = on_result
        self._on_error = on_error

    def send_notification(
        self,
        app: str,
        title: str,
        text: str,
        ts: int | None = None,
        *,
        silent: bool = False,
    ) -> None:
        char = self._connection.get_characteristic("notification")
        if char is None:
            if not silent:
                self._notify_error("Watch not connected")
            return
        payload = notification_char.encode_notification(
            app, title, text, ts or int(time.time())
        )
        thread = threading.Thread(
            target=self._do_send,
            args=(char, payload, silent),
            daemon=True,
        )
        thread.start()

    def _do_send(self, characteristic, payload: bytes, silent: bool) -> None:
        with self._send_lock:
            try:
                self._ble.write_characteristic(
                    characteristic, payload, write_type="default"
                )

                _uuid, raw = self._ble.wait_for_notification(
                    uuid_filter=NOTIFICATION_CHAR_UUID
                )
                success = len(raw) > 0 and raw[0] == 0x01

                if self._on_result and not silent:
                    self._on_result(success)
            except BleConnectionError as exc:
                if not silent:
                    self._notify_error(str(exc))
                else:
                    logger.debug("Silent notification send failed: %s", exc)
            except Exception as exc:
                if not silent:
                    self._notify_error(f"Notification send failed: {exc}")
                else:
                    logger.debug("Silent notification send failed: %s", exc)

    def _notify_error(self, message: str) -> None:
        if self._on_error:
            self._on_error(message)
