from __future__ import annotations

import json

from ..constants import NOTIFICATION_CHAR_UUID, NOTIFICATION_MAX_SIZE


def uuid() -> str:
    return NOTIFICATION_CHAR_UUID


def encode_notification(app: str, title: str, text: str, ts: int) -> bytes:
    payload = json.dumps(
        {"app": app, "title": title, "text": text, "ts": ts},
        separators=(",", ":"),
        ensure_ascii=False,
    )
    encoded = payload.encode("utf-8")
    if len(encoded) > NOTIFICATION_MAX_SIZE:
        overflow = len(encoded) - NOTIFICATION_MAX_SIZE
        truncated = text[: len(text) - overflow - 3] + "..."
        return encode_notification(app, title, truncated, ts)
    return encoded
