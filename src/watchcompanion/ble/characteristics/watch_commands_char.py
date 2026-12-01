from __future__ import annotations

from ..constants import WATCH_COMMANDS_CHAR_UUID


def uuid() -> str:
    return WATCH_COMMANDS_CHAR_UUID


def decode_command(data: bytes) -> str | None:
    raw = data.rstrip(b"\x00")
    if not raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def is_command(text: str) -> bool:
    return text.startswith("CMD:") or text.startswith("EVT:")
