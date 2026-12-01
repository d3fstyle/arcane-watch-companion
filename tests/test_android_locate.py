from __future__ import annotations

from types import SimpleNamespace

from watchcompanion import android_locate


def test_handle_locate_write_starts_on_start_command():
    calls = []

    handled = android_locate.handle_locate_write(
        bytes([android_locate.LOCATE_COMMAND_START]),
        lambda: calls.append(None),
    )

    assert handled is True
    assert calls == [None]


def test_handle_locate_write_rejects_unknown_command():
    calls = []

    handled = android_locate.handle_locate_write(b"\x7F", calls.append)

    assert handled is False
    assert calls == []


def test_android_receiver_start_registers_gatt_server(monkeypatch):
    app = SimpleNamespace()
    started = []

    monkeypatch.setattr(
        android_locate,
        "start_locate_gatt_server",
        lambda app_arg, on_locate_request: (
            started.append((app_arg, on_locate_request)) or ("server", "callback")
        ),
    )

    receiver = android_locate.AndroidWatchLocateReceiver(app)
    callback = lambda: None

    receiver.start(callback)

    assert started == [(app, callback)]
