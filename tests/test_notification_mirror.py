from __future__ import annotations

from watchcompanion.ble.characteristics import notification_char
from watchcompanion.ble.constants import NOTIFICATION_CHAR_UUID, NOTIFICATION_MAX_SIZE


def test_notification_payload_fits_and_round_trips_fields():
    payload = notification_char.encode_notification(
        "com.whatsapp", "Alice", "Hello from phone", 1_700_000_000
    )
    assert len(payload) <= NOTIFICATION_MAX_SIZE
    text = payload.decode("utf-8")
    assert '"app":"com.whatsapp"' in text
    assert '"title":"Alice"' in text
    assert '"text":"Hello from phone"' in text
    assert notification_char.uuid() == NOTIFICATION_CHAR_UUID


def test_notification_payload_truncates_long_text():
    long_text = "x" * 500
    payload = notification_char.encode_notification("app", "title", long_text, 123)
    assert len(payload) <= NOTIFICATION_MAX_SIZE
    assert payload.decode("utf-8").endswith('..."}') or "..." in payload.decode("utf-8")
