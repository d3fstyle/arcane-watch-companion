from __future__ import annotations

from ..constants import WIFI_CONFIG_CHAR_UUID


def uuid() -> str:
    return WIFI_CONFIG_CHAR_UUID


def encode_credentials(ssid: str, password: str) -> bytes:
    return f"{ssid}\n{password}".encode("utf-8")
