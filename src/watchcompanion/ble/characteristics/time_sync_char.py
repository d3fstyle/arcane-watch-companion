from __future__ import annotations

from datetime import datetime

from ..constants import TIME_SYNC_CHAR_UUID, TIME_SYNC_SUCCESS, TIME_SYNC_ERROR


def uuid() -> str:
    return TIME_SYNC_CHAR_UUID


def encode_payload(moment: datetime | None = None) -> bytes:
    moment = (moment or datetime.now()).astimezone()
    year = moment.year
    return bytes([
        year & 0xFF,
        (year >> 8) & 0xFF,
        moment.month,
        moment.day,
        moment.hour,
        moment.minute,
        moment.second,
    ])


def decode_response(data: bytes) -> bool:
    return data == TIME_SYNC_SUCCESS
