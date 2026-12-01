"""Helpers for persisting lightweight app preferences."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class DevicePreferenceStore:
    """Simple JSON-backed storage for the selected smartwatch."""

    path: Path

    def __post_init__(self) -> None:
        self.path = Path(self.path)

    def load_default(self) -> str | None:
        """Return the previously stored device address, if any."""

        record = self._read()
        value = record.get("default_device_address")
        if isinstance(value, str) and value.strip():
            return value
        return None

    def save_default(self, address: str) -> None:
        """Persist the provided Bluetooth address as the default option."""

        payload = self._read()
        payload["default_device_address"] = address
        self._write(payload)

    def load_default_name(self) -> str | None:
        """Return the previously stored device name, if any."""

        record = self._read()
        value = record.get("default_device_name")
        if isinstance(value, str) and value.strip():
            return value
        return None

    def save_default_name(self, name: str) -> None:
        """Persist the provided device name as a stable default identifier."""

        payload = self._read()
        payload["default_device_name"] = name
        self._write(payload)

    def load_locate_sound_path(self) -> str | None:
        """Return the previously stored locate-sound file path, if any."""

        record = self._read()
        value = record.get("locate_sound_path")
        if isinstance(value, str) and value.strip():
            return value
        return None

    def save_locate_sound_path(self, path: str) -> None:
        """Persist the provided MP3 path for the locate alarm."""

        payload = self._read()
        payload["locate_sound_path"] = path
        self._write(payload)

    def load_wifi_password(self) -> str | None:
        record = self._read()
        value = record.get("wifi_password")
        if isinstance(value, str):
            return value
        return None

    def save_wifi_password(self, password: str) -> None:
        payload = self._read()
        payload["wifi_password"] = password
        self._write(payload)

    def load_wifi_ssid(self) -> str | None:
        record = self._read()
        value = record.get("wifi_ssid")
        if isinstance(value, str) and value.strip():
            return value.strip()
        return None

    def save_wifi_ssid(self, ssid: str) -> None:
        payload = self._read()
        payload["wifi_ssid"] = ssid.strip()
        self._write(payload)

    def save_wifi_credentials(self, ssid: str, password: str) -> None:
        payload = self._read()
        payload["wifi_ssid"] = ssid.strip()
        payload["wifi_password"] = password
        self._write(payload)

    def clear_wifi_password(self) -> None:
        payload = self._read()
        if "wifi_password" in payload:
            payload.pop("wifi_password")
            if payload:
                self._write(payload)
            else:
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    pass

    def clear_default(self) -> None:
        """Forget the currently stored default device."""

        payload = self._read()
        removed = False
        for key in ("default_device_address", "default_device_name"):
            if key in payload:
                payload.pop(key)
                removed = True
        if removed:
            if payload:
                self._write(payload)
            else:
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    pass

    def clear_locate_sound_path(self) -> None:
        """Forget the currently stored locate-sound path."""

        payload = self._read()
        if "locate_sound_path" in payload:
            payload.pop("locate_sound_path")
            if payload:
                self._write(payload)
            else:
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    pass

    def _write(self, payload: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.suffix:
            temp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        else:
            temp_path = self.path.with_name(self.path.name + ".tmp")

        temp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        temp_path.replace(self.path)

    def _read(self) -> dict[str, Any]:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        except OSError:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        if isinstance(data, dict):
            return data
        return {}
