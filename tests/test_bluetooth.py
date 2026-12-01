from datetime import datetime, timezone

import pytest

from watchcompanion import bluetooth


def test_time_payload_has_timezone_and_newline():
    moment = datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    payload = bluetooth.build_time_payload(moment)

    assert payload == moment.astimezone().strftime("%Y-%m-%dT%H:%M:%S%z") + "\n"


def test_non_android_backend_is_disabled(monkeypatch):
    monkeypatch.delenv("ANDROID_ROOT", raising=False)
    backend = bluetooth.create_backend()

    assert isinstance(backend, bluetooth.DummyBluetoothBackend)
    assert backend.supported is False

    with pytest.raises(bluetooth.BluetoothUnavailableError):
        backend.sync_time()


def test_device_hint_env_is_used(monkeypatch):
    monkeypatch.delenv("ANDROID_ROOT", raising=False)
    monkeypatch.setenv("WATCHCOMPANION_DEVICE_HINT", "Watch-A")
    backend = bluetooth.create_backend()

    assert backend.target_hint == "Watch-A"


def test_android_backend_falls_back_when_rubicon_is_unavailable(monkeypatch):
    monkeypatch.setenv("ANDROID_ROOT", "/system")

    def fail_backend(*, target_hint, service_uuid, characteristic_uuid):
        raise ValueError("Can't find Rubicon library")

    monkeypatch.setattr(bluetooth, "AndroidBluetoothBackend", fail_backend)

    backend = bluetooth.create_backend()

    assert isinstance(backend, bluetooth.DummyBluetoothBackend)
    assert backend.supported is False
    assert backend.reason == "Can't find Rubicon library"


def test_android_backend_uses_chaquopy_android_imports(monkeypatch):
    class FakeAdapter:
        @staticmethod
        def getDefaultAdapter():
            return object()

    class FakeUUID:
        @staticmethod
        def fromString(value):
            return value

    monkeypatch.setattr(bluetooth, "_running_on_android", lambda: True)
    monkeypatch.setattr(
        bluetooth,
        "_load_android_bluetooth_classes",
        lambda: (FakeAdapter, FakeUUID),
    )

    backend = bluetooth.create_backend()

    assert isinstance(backend, bluetooth.AndroidBluetoothBackend)


def test_current_time_gatt_payload_is_10_bytes():
    moment = datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    local_moment = moment.astimezone()

    payload = bluetooth.build_current_time_gatt_payload(moment)

    assert payload == bytes(
        [
            local_moment.year & 0xFF,
            (local_moment.year >> 8) & 0xFF,
            local_moment.month,
            local_moment.day,
            local_moment.hour,
            local_moment.minute,
            local_moment.second,
            local_moment.isoweekday(),
            0,
            1,
        ]
    )


def test_current_time_gatt_payload_appends_sender_metadata():
    moment = datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc)

    payload = bluetooth.build_current_time_gatt_payload(
        moment,
        sender_id="watchcompanion.android",
        sender_name="Google Pixel 8",
    )

    assert payload[:10] == bluetooth.build_current_time_gatt_payload(moment)
    assert payload[10:13] == bluetooth.SYNC_METADATA_MAGIC
    assert payload[13] == len("watchcompanion.android")
    assert payload[14:36] == b"watchcompanion.android"
    assert payload[36] == len("Google Pixel 8")
    assert payload[37:] == b"Google Pixel 8"


def test_clean_sender_name_trims_empty_values():
    assert bluetooth._clean_sender_name(None) is None
    assert bluetooth._clean_sender_name("   ") is None
    assert bluetooth._clean_sender_name("  Pixel 8  ") == "Pixel 8"


def test_build_sync_metadata_is_empty_without_fields():
    assert bluetooth.build_sync_metadata() == b""


def test_characteristic_uuid_env_is_used(monkeypatch):
    monkeypatch.delenv("ANDROID_ROOT", raising=False)
    monkeypatch.setenv(
        "WATCHCOMPANION_CHARACTERISTIC_UUID",
        "00002A2B-0000-1000-8000-00805F9B34FB",
    )

    backend = bluetooth.create_backend()

    assert backend.characteristic_uuid == "00002A2B-0000-1000-8000-00805F9B34FB"


def test_default_service_uuid_targets_environmental_sensing(monkeypatch):
    monkeypatch.delenv("ANDROID_ROOT", raising=False)

    backend = bluetooth.create_backend()

    assert backend.service_uuid == "0000181A-0000-1000-8000-00805F9B34FB"


def test_service_uuid_env_is_used(monkeypatch):
    monkeypatch.delenv("ANDROID_ROOT", raising=False)
    monkeypatch.setenv(
        "WATCHCOMPANION_SERVICE_UUID",
        "00001800-0000-1000-8000-00805F9B34FB",
    )

    backend = bluetooth.create_backend()

    assert backend.service_uuid == "00001800-0000-1000-8000-00805F9B34FB"


def test_select_device_falls_back_to_matching_name_when_address_changes(monkeypatch):
    class FakeBondedDevice:
        def __init__(self, address, name):
            self._address = address
            self._name = name

        def getAddress(self):
            return self._address

        def getName(self):
            return self._name

    class FakeAdapter:
        @staticmethod
        def getDefaultAdapter():
            return SimpleAdapter()

    class SimpleAdapter:
        def getBondedDevices(self):
            class FakeSet:
                def isEmpty(self):
                    return False

                def toArray(self):
                    return [FakeBondedDevice("22:33:44:55:66:77", "Pixel Watch")]

            return FakeSet()

    class FakeUUID:
        @staticmethod
        def fromString(value):
            return value

    monkeypatch.setattr(bluetooth, "_load_android_bluetooth_classes", lambda: (FakeAdapter, FakeUUID))

    backend = bluetooth.AndroidBluetoothBackend(
        target_hint=None,
        service_uuid=bluetooth.DEFAULT_SERVICE_UUID,
        characteristic_uuid=bluetooth.DEFAULT_CHARACTERISTIC_UUID,
    )

    selected = backend._select_device(
        bluetooth.PairedDevice(address="AA:BB:CC:DD:EE:FF", name="Pixel Watch")
    )

    assert selected.getName() == "Pixel Watch"


def test_sender_device_name_prefers_android_device_name(monkeypatch):
    class SimpleAdapter:
        def getName(self):
            return "Bluetooth Adapter Name"

    backend = object.__new__(bluetooth.AndroidBluetoothBackend)
    backend._adapter = SimpleAdapter()
    monkeypatch.setattr(
        backend,
        "_android_device_name",
        lambda: "Alice's Phone",
    )

    assert backend._sender_device_name() == "Alice's Phone"


def test_sender_device_name_falls_back_to_adapter_name(monkeypatch):
    class SimpleAdapter:
        def getName(self):
            return "Bluetooth Adapter Name"

    backend = object.__new__(bluetooth.AndroidBluetoothBackend)
    backend._adapter = SimpleAdapter()
    monkeypatch.setattr(backend, "_android_device_name", lambda: None)

    assert backend._sender_device_name() == "Bluetooth Adapter Name"
