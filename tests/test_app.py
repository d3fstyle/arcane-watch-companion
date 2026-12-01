from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace


class FakeApp:
    pass


class FakeWidget:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.children = []
        for key, value in kwargs.items():
            setattr(self, key, value)

    def add(self, child):
        self.children.append(child)


class FakeMainWindow(FakeWidget):
    def show(self):
        self.shown = True


fake_toga = SimpleNamespace(
    App=FakeApp,
    Button=FakeWidget,
    Label=FakeWidget,
    MainWindow=FakeMainWindow,
    Selection=FakeWidget,
    Box=FakeWidget,
    ScrollContainer=FakeWidget,
)

sys.modules.setdefault("toga", fake_toga)
sys.modules.setdefault("toga.style", SimpleNamespace(Pack=lambda **kwargs: kwargs))
sys.modules.setdefault(
    "toga.style.pack", SimpleNamespace(CENTER="center", COLUMN="column", LEFT="left", ROW="row")
)

from watchcompanion.app import WatchCompanionApp
from watchcompanion.bluetooth import PairedDevice


class FakeBackend:
    supported = True
    reason = None

    def __init__(self, devices):
        self.devices = devices
        self.sync_calls = []

    def list_paired_devices(self):
        return list(self.devices)

    def sync_time(self, *, device):
        self.sync_calls.append(device)
        return SimpleNamespace(sent_at="now", device_name=device.name)


class FakeThread:
    def __init__(self, target, kwargs, daemon):
        self.target = target
        self.kwargs = kwargs
        self.daemon = daemon
        self.started = False

    def start(self):
        self.started = True

    def is_alive(self):
        return self.started


def build_app_with_devices(devices):
    app = object.__new__(WatchCompanionApp)
    app.backend = FakeBackend(devices)
    app._device_lookup = {
        app._format_device_label(device): device for device in devices
    }
    app._selected_device = None
    app._sync_thread = None
    app._suppress_selector_events = False
    app._selector_placeholder = "Select a smartwatch..."
    app._no_devices_label = "No paired devices detected"
    app._default_device_address = None
    app._default_device_name = None
    app.device_selector = SimpleNamespace(value=None, enabled=True)
    app.connect_button = SimpleNamespace(enabled=False, text="Send Time Update")
    app.reset_button = SimpleNamespace(enabled=False)
    app.status_label = SimpleNamespace(text="")
    app.device_info_label = SimpleNamespace(text="")
    app.last_sync_label = SimpleNamespace(text="")
    app.loop = SimpleNamespace(call_soon_threadsafe=lambda callback, *args: callback(*args))
    return app


def test_startup_does_not_use_unsupported_spacing_style(monkeypatch):
    def strict_pack(**kwargs):
        if "spacing" in kwargs:
            raise NameError("Unknown style 'spacing'")
        return kwargs

    monkeypatch.setattr("watchcompanion.app.Pack", strict_pack)
    monkeypatch.setattr("watchcompanion.app.create_backend", lambda device_hint=None: FakeBackend([]))
    monkeypatch.setattr(
        "watchcompanion.app.DevicePreferenceStore",
        lambda path: SimpleNamespace(
            load_default=lambda: None,
            load_default_name=lambda: None,
            save_default=lambda address: None,
            save_default_name=lambda name: None,
            clear_default=lambda: None,
        ),
    )

    app = object.__new__(WatchCompanionApp)
    app.formal_name = "Watch Companion"
    app.paths = SimpleNamespace(config=Path("/tmp"))

    app.startup()

    assert app.main_window.shown is True


def test_startup_requests_bluetooth_permission_before_listing_devices(monkeypatch):
    monkeypatch.setattr("watchcompanion.app.Pack", lambda **kwargs: kwargs)
    monkeypatch.setattr(
        "watchcompanion.app.create_backend", lambda device_hint=None: FakeBackend([])
    )
    monkeypatch.setattr(
        "watchcompanion.app.DevicePreferenceStore",
        lambda path: SimpleNamespace(
            load_default=lambda: None,
            load_default_name=lambda: None,
            save_default=lambda address: None,
            save_default_name=lambda name: None,
            clear_default=lambda: None,
        ),
    )

    requested = []
    refreshed = []

    monkeypatch.setattr(
        WatchCompanionApp,
        "_needs_bluetooth_permission",
        lambda self: True,
    )
    monkeypatch.setattr(
        WatchCompanionApp,
        "_request_bluetooth_permission",
        lambda self: requested.append(True),
    )
    monkeypatch.setattr(
        WatchCompanionApp,
        "_refresh_device_selector",
        lambda self: refreshed.append(True),
    )

    app = object.__new__(WatchCompanionApp)
    app.formal_name = "Watch Companion"
    app.paths = SimpleNamespace(config=Path("/tmp"))

    app.startup()

    assert requested == [True]
    assert refreshed == []


def test_request_bluetooth_permission_requests_connect_and_scan(monkeypatch):
    recorded = {}

    monkeypatch.setattr(
        "watchcompanion.app._load_android_permission_api",
        lambda: (
            SimpleNamespace(
                permission=SimpleNamespace(
                    BLUETOOTH_CONNECT="android.permission.BLUETOOTH_CONNECT",
                    BLUETOOTH_SCAN="android.permission.BLUETOOTH_SCAN",
                )
            ),
            SimpleNamespace(PERMISSION_GRANTED=1),
            35,
        ),
    )

    app = build_app_with_devices([])
    app._impl = SimpleNamespace(
        request_permissions=lambda permissions, on_complete: recorded.update(
            {"permissions": permissions, "on_complete": on_complete}
        )
    )

    app._request_bluetooth_permission()

    assert recorded["permissions"] == [
        "android.permission.BLUETOOTH_CONNECT",
        "android.permission.BLUETOOTH_SCAN",
    ]


def test_needs_bluetooth_permission_when_scan_is_missing(monkeypatch):
    permission_states = {
        "android.permission.BLUETOOTH_CONNECT": 1,
        "android.permission.BLUETOOTH_SCAN": 0,
    }

    monkeypatch.setattr("watchcompanion.app._running_on_android", lambda: True)
    monkeypatch.setattr(
        "watchcompanion.app._load_android_permission_api",
        lambda: (
            SimpleNamespace(
                permission=SimpleNamespace(
                    BLUETOOTH_CONNECT="android.permission.BLUETOOTH_CONNECT",
                    BLUETOOTH_SCAN="android.permission.BLUETOOTH_SCAN",
                )
            ),
            SimpleNamespace(PERMISSION_GRANTED=1),
            35,
        ),
    )

    app = build_app_with_devices([])
    app._impl = SimpleNamespace(
        _native_checkSelfPermission=lambda permission: permission_states[permission]
    )

    assert app._needs_bluetooth_permission() is True


def test_startup_wraps_content_in_vertical_scroll_container(monkeypatch):
    monkeypatch.setattr("watchcompanion.app.Pack", lambda **kwargs: kwargs)
    monkeypatch.setattr(
        "watchcompanion.app.create_backend", lambda device_hint=None: FakeBackend([])
    )
    monkeypatch.setattr(
        "watchcompanion.app.DevicePreferenceStore",
        lambda path: SimpleNamespace(
            load_default=lambda: None,
            load_default_name=lambda: None,
            save_default=lambda address: None,
            save_default_name=lambda name: None,
            clear_default=lambda: None,
        ),
    )

    app = object.__new__(WatchCompanionApp)
    app.formal_name = "Watch Companion"
    app.paths = SimpleNamespace(config=Path("/tmp"))

    app.startup()

    assert isinstance(app.main_window.content, FakeWidget)
    assert app.main_window.content.vertical is True
    assert app.main_window.content.horizontal is False


def test_error_state_keeps_full_message_in_status_label():
    app = build_app_with_devices([])

    app._set_error_state("Bluetooth operation failed: synthetic socket error")

    assert app.status_label.text == (
        "Sync failed: Bluetooth operation failed: synthetic socket error"
    )


def test_selecting_device_only_updates_selection(monkeypatch):
    device = PairedDevice(address="AA:BB:CC:DD:EE:FF", name="Pixel Watch")
    app = build_app_with_devices([device])
    thread = FakeThread(target=None, kwargs={}, daemon=True)

    monkeypatch.setattr("watchcompanion.app.threading.Thread", lambda **kwargs: thread)

    app.handle_device_selection(
        SimpleNamespace(value=app._format_device_label(device))
    )

    assert app._selected_device == device
    assert app.backend.sync_calls == []
    assert app.connect_button.enabled is True


def test_startup_shows_remembered_locate_sound(monkeypatch):
    monkeypatch.setattr("watchcompanion.app.Pack", lambda **kwargs: kwargs)
    monkeypatch.setattr(
        "watchcompanion.app.create_backend", lambda device_hint=None: FakeBackend([])
    )
    monkeypatch.setattr(
        "watchcompanion.app.DevicePreferenceStore",
        lambda path: SimpleNamespace(
            load_default=lambda: None,
            load_default_name=lambda: None,
            save_default=lambda address: None,
            save_default_name=lambda name: None,
            clear_default=lambda: None,
            load_locate_sound_path=lambda: "/music/locate.mp3",
            save_locate_sound_path=lambda path: None,
            clear_locate_sound_path=lambda: None,
        ),
    )


def test_refresh_selector_reuses_default_device_by_name_when_address_changes():
    device = PairedDevice(address="22:33:44:55:66:77", name="Pixel Watch")
    app = build_app_with_devices([device])
    app._default_device_address = "AA:BB:CC:DD:EE:FF"
    app._default_device_name = "Pixel Watch"
    app.device_selector.items = []

    app._refresh_device_selector()

    assert app._selected_device == device
    assert app.device_selector.value == app._format_device_label(device)


def test_apply_selector_availability_locks_selector_when_default_name_exists():
    device = PairedDevice(address="22:33:44:55:66:77", name="Pixel Watch")
    app = build_app_with_devices([device])
    app._default_device_name = "Pixel Watch"

    app._apply_selector_availability()

    assert app.device_selector.enabled is False


def test_startup_shows_remembered_locate_sound(monkeypatch):
    monkeypatch.setattr(
        "watchcompanion.app.build_locate_services",
        lambda app, preference_store: SimpleNamespace(
            controller=SimpleNamespace(sound_path="/music/locate.mp3"),
            file_picker=SimpleNamespace(),
            receiver=SimpleNamespace(start=lambda on_locate_request: None),
        ),
    )

    app = object.__new__(WatchCompanionApp)
    app.formal_name = "Watch Companion"
    app.paths = SimpleNamespace(config=Path("/tmp"))

    app.startup()

    assert app.locate_sound_label.args[0] == "Locate sound: locate.mp3"


def test_select_sound_result_updates_controller_and_label():
    controller = SimpleNamespace(sound_path=None)
    app = build_app_with_devices([])
    app.locate_controller = controller
    app.locate_sound_label = SimpleNamespace(text="")

    def set_sound_path(path):
        controller.sound_path = path

    controller.set_sound_path = set_sound_path

    app._handle_locate_sound_selection("/storage/emulated/0/Music/custom.mp3")

    assert controller.sound_path == "/storage/emulated/0/Music/custom.mp3"
    assert app.locate_sound_label.text == "Locate sound: custom.mp3"
