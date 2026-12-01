from __future__ import annotations

import logging
import threading

from ..ble.characteristics import watch_commands_char
from ..ble.connection_manager import BleConnectionError
from ..ble.constants import SERVICE_UUID, WATCH_COMMANDS_CHAR_UUID

logger = logging.getLogger(__name__)


class CommandController:
    def __init__(self, ble_manager, connection_controller):
        self._ble = ble_manager
        self._connection = connection_controller
        self._on_command_received = None
        self._on_error = None
        self._listening = False
        self._thread = None

    def set_callbacks(self, *, on_command_received, on_error) -> None:
        self._on_command_received = on_command_received
        self._on_error = on_error

    def start_listening(self) -> None:
        if self._listening:
            return
        self._listening = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()

    def stop_listening(self) -> None:
        self._listening = False
        self._thread = None

    def _listen_loop(self) -> None:
        while self._listening:
            try:
                uuid_str, raw = self._ble.wait_for_notification(
                    uuid_filter=WATCH_COMMANDS_CHAR_UUID, timeout_ms=30000
                )
            except BleConnectionError:
                continue
            except Exception:
                continue

            text = watch_commands_char.decode_command(raw)
            if text and self._on_command_received:
                self._on_command_received(text)

    @staticmethod
    def parse_command(text: str) -> tuple[str, str | None]:
        parts = text.strip().split(":", 2)
        if len(parts) >= 2:
            cmd_type = f"{parts[0]}:{parts[1]}"
            args = parts[2] if len(parts) > 2 else None
            return cmd_type, args
        return text.strip(), None
