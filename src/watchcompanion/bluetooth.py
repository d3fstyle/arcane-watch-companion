"""Bluetooth helpers for synchronizing the smartwatch clock."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

logger = logging.getLogger(__name__)

DEFAULT_SERVICE_UUID = "0000181A-0000-1000-8000-00805F9B34FB"
DEFAULT_CHARACTERISTIC_UUID = "00002A2B-0000-1000-8000-00805F9B34FB"
SYNC_METADATA_MAGIC = b"WC1"
SYNC_SENDER_ID = "watchcompanion.android"


class BluetoothSyncError(RuntimeError):
    """Base error for sync attempts."""


class BluetoothUnavailableError(BluetoothSyncError):
    """Raised when Bluetooth cannot be accessed on the device."""


class BluetoothDeviceNotFoundError(BluetoothSyncError):
    """Raised when an expected bonded device cannot be found."""


BACKEND_INIT_ERRORS = (BluetoothSyncError, ImportError, ValueError)


@dataclass(slots=True)
class SyncResult:
    """Represents the outcome of a sync attempt."""

    sent_at: datetime
    payload: str | bytes
    device_name: str | None


@dataclass(slots=True)
class PairedDevice:
    """Description of a bonded Bluetooth device."""

    address: str
    name: str | None = None

    def label(self) -> str:
        return self.name or self.address


def build_time_payload(moment: datetime | None = None) -> str:
    """Format the timestamp payload expected by the watch firmware."""

    moment = (moment or datetime.now(timezone.utc)).astimezone()
    return moment.strftime("%Y-%m-%dT%H:%M:%S%z") + "\n"


class BaseBluetoothBackend:
    """Common functionality shared by all Bluetooth backends."""

    supported: bool = True
    reason: str | None = None

    def __init__(
        self,
        *,
        target_hint: str | None,
        service_uuid: str,
        characteristic_uuid: str,
    ):
        self.target_hint = target_hint
        self.service_uuid = service_uuid or DEFAULT_SERVICE_UUID
        self.characteristic_uuid = (
            characteristic_uuid or DEFAULT_CHARACTERISTIC_UUID
        )

    def sync_time(
        self, *, moment: datetime | None = None, device: PairedDevice | None = None
    ) -> SyncResult:
        moment = (moment or datetime.now(timezone.utc)).astimezone()
        payload = self.build_sync_payload(moment)
        device_name = self._send_payload(payload, device=device)
        return SyncResult(sent_at=moment, payload=payload, device_name=device_name)

    def build_sync_payload(self, moment: datetime) -> str | bytes:
        return build_time_payload(moment)

    def list_paired_devices(self) -> list[PairedDevice]: # pragma: no cover - interface
        return []

    def send_notification(
        self, *, device: PairedDevice, text: str
    ) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def _send_payload(
        self, payload: str | bytes, *, device: PairedDevice | None
    ) -> str | None: # pragma: no cover - interface
        raise NotImplementedError


class DummyBluetoothBackend(BaseBluetoothBackend):
    """Fallback backend used outside Android packages."""

    supported = False

    def __init__(
        self,
        *,
        reason: str,
        target_hint: str | None,
        service_uuid: str,
        characteristic_uuid: str,
    ):
        super().__init__(
            target_hint=target_hint,
            service_uuid=service_uuid,
            characteristic_uuid=characteristic_uuid,
        )
        self.reason = reason

    def sync_time(
        self, *, moment: datetime | None = None, device: PairedDevice | None = None
    ) -> SyncResult: # pragma: no cover - trivial
        raise BluetoothUnavailableError(self.reason)

    def send_notification(
        self, *, device: PairedDevice, text: str
    ) -> bool:  # pragma: no cover - trivial
        raise BluetoothUnavailableError(self.reason)


class AndroidBluetoothBackend(BaseBluetoothBackend):
    """Backend that talks to the Android Bluetooth stack via Chaquopy."""

    def __init__(
        self,
        *,
        target_hint: str | None,
        service_uuid: str,
        characteristic_uuid: str,
    ):
        super().__init__(
            target_hint=target_hint,
            service_uuid=service_uuid,
            characteristic_uuid=characteristic_uuid,
        )

        self._BluetoothAdapter, self._UUID = _load_android_bluetooth_classes()
        self._adapter = self._BluetoothAdapter.getDefaultAdapter()
        if self._adapter is None:
            raise BluetoothUnavailableError(
                "Bluetooth adapter is not available on this device"
            )

    def list_paired_devices(
        self,
    ) -> list[PairedDevice]:  # pragma: no cover - Android only
        try:
            devices = self._bonded_devices()
        except Exception as exc:
            raise BluetoothSyncError(f"Bluetooth operation failed: {exc}") from exc

        paired: list[PairedDevice] = []
        for device in devices:
            address = self._read_device_attr(device.getAddress)
            if not address:
                continue
            name = self._read_device_attr(device.getName)
            paired.append(PairedDevice(address=address, name=name))

        paired.sort(key=lambda d: (d.name or d.address).lower())
        logger.info("Android backend discovered %d bonded devices", len(paired))
        return paired

    def build_sync_payload(self, moment: datetime) -> bytes:
        sender_name = self._sender_device_name()
        payload = build_current_time_gatt_payload(
            moment,
            sender_id=SYNC_SENDER_ID,
            sender_name=sender_name,
        )
        metadata = payload[10:] if len(payload) > 10 else b""
        logger.info(
            "Prepared time sync payload: sender_id=%r sender_name=%r payload_len=%d metadata_hex=%s",
            SYNC_SENDER_ID,
            sender_name,
            len(payload),
            metadata.hex() or "none",
        )
        return payload

    def send_notification(
        self, *, device: PairedDevice, text: str
    ) -> bool:  # pragma: no cover - requires Android runtime
        try:
            from .android_ble import write_notification

            target = self._select_device(device)
            target_name = self._read_device_attr(target.getName)
            target_address = self._read_device_attr(target.getAddress)
            logger.info(
                "Sending notification to watch: target_name=%r target_address=%r text=%s",
                target_name,
                target_address,
                text,
            )
            self._adapter.cancelDiscovery()
            return write_notification(
                device=target,
                service_uuid=self._UUID.fromString(self.service_uuid),
                characteristic_uuid=self._UUID.fromString(self.characteristic_uuid),
                text=text,
            )
        except Exception as exc:
            raise BluetoothSyncError(f"Bluetooth operation failed: {exc}") from exc

    def _send_payload(
        self, payload: str | bytes, *, device: PairedDevice | None
    ) -> str | None: # pragma: no cover - requires Android runtime
        try:
            from .android_ble import write_time_value

            target = self._select_device(device)
            target_name = self._read_device_attr(target.getName)
            target_address = self._read_device_attr(target.getAddress)
            raw_payload = bytes(payload)
            logger.info(
                "Sending time sync payload to watch: target_name=%r target_address=%r service_uuid=%s characteristic_uuid=%s payload_len=%d payload_hex=%s",
                target_name,
                target_address,
                self.service_uuid,
                self.characteristic_uuid,
                len(raw_payload),
                raw_payload.hex(),
            )
            self._adapter.cancelDiscovery()
            return write_time_value(
                device=target,
                service_uuid=self._UUID.fromString(self.service_uuid),
                characteristic_uuid=self._UUID.fromString(self.characteristic_uuid),
                payload=raw_payload,
            )
        except Exception as exc:
            raise BluetoothSyncError(f"Bluetooth operation failed: {exc}") from exc

    def _select_device(
        self, target: PairedDevice | None
    ):  # pragma: no cover - requires Android runtime
        devices = self._bonded_devices()
        if not devices:
            raise BluetoothDeviceNotFoundError("No bonded Bluetooth devices were found")

        if target:
            target_name = (target.name or "").strip().lower()
            for candidate in devices:
                address = self._read_device_attr(candidate.getAddress)
                if address and address.lower() == target.address.lower():
                    return candidate
            if target_name:
                for candidate in devices:
                    name = self._read_device_attr(candidate.getName)
                    if name and name.strip().lower() == target_name:
                        logger.info(
                            "Resolved bonded device %s by name after address changed",
                            target.name,
                        )
                        return candidate
            raise BluetoothDeviceNotFoundError(
                "The selected smartwatch is no longer paired"
            )

        if self.target_hint:
            hint = self.target_hint.lower()
            matcher: Callable[[object], bool] = lambda d: self._matches_hint(d, hint)
            for device in devices:
                if matcher(device):
                    return device

        return devices[0]

    def _bonded_devices(self):  # pragma: no cover - requires Android runtime
        bonded_devices = self._adapter.getBondedDevices()
        if bonded_devices is None or bonded_devices.isEmpty():
            return []
        return list(bonded_devices.toArray())

    def _sender_device_name(self) -> str | None:  # pragma: no cover - Android runtime
        name = self._android_device_name()
        if name:
            return name

        try:
            name = self._adapter.getName()
        except Exception:
            name = None
        text = _clean_sender_name(name)
        if text:
            return text

        try:
            from android.os import Build

            parts = []
            manufacturer = getattr(Build, "MANUFACTURER", None)
            model = getattr(Build, "MODEL", None)
            for value in (manufacturer, model):
                if value is None:
                    continue
                text = str(value).strip()
                if not text:
                    continue
                if text.lower() not in {part.lower() for part in parts}:
                    parts.append(text)
            if parts:
                return " ".join(parts)
        except Exception:
            logger.debug("Unable to resolve Android sender device name", exc_info=True)

        return None

    def _android_device_name(self) -> str | None:  # pragma: no cover - Android runtime
        try:
            from android.provider import Settings
            from org.beeware.android import MainActivity

            context = MainActivity.singletonThis.getApplicationContext()
            resolver = context.getContentResolver()
            key = getattr(Settings.Global, "DEVICE_NAME", "device_name")
            return _clean_sender_name(Settings.Global.getString(resolver, key))
        except Exception:
            logger.debug("Unable to resolve Android global device name", exc_info=True)
            return None

    def _read_device_attr(
        self, getter: Callable[[], object | None]
    ) -> str | None:  # pragma: no cover - requires Android runtime
        try:
            value = getter()
        except Exception:
            value = None
        if value is None:
            return None
        return str(value)

    def _matches_hint(
        self, device, hint: str
    ) -> bool:  # pragma: no cover - requires Android runtime
        label_parts = []
        for getter in (device.getName, device.getAddress):
            value = self._read_device_attr(getter)
            if value:
                label_parts.append(value.lower())
        return any(hint in label for label in label_parts)


def _load_android_bluetooth_classes():
    from android.bluetooth import BluetoothAdapter
    from java.util import UUID

    return BluetoothAdapter, UUID


def _clean_sender_name(value: object | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def build_current_time_gatt_payload(
    moment: datetime | None = None,
    *,
    sender_id: str | None = None,
    sender_name: str | None = None,
) -> bytes:
    moment = (moment or datetime.now(timezone.utc)).astimezone()

    payload = bytes(
        [
            moment.year & 0xFF,
            (moment.year >> 8) & 0xFF,
            moment.month,
            moment.day,
            moment.hour,
            moment.minute,
            moment.second,
            moment.isoweekday(),
            0,
            1,
        ]
    )

    metadata = build_sync_metadata(sender_id=sender_id, sender_name=sender_name)
    if metadata:
        payload += metadata

    return payload


def build_sync_metadata(
    *, sender_id: str | None = None, sender_name: str | None = None
) -> bytes:
    fields: list[bytes] = []
    for value in (sender_id, sender_name):
        text = (value or "").strip()
        if not text:
            fields.append(b"")
            continue
        encoded = text.encode("utf-8")[:255]
        fields.append(encoded)

    if not any(fields):
        return b""

    metadata = bytearray(SYNC_METADATA_MAGIC)
    for field in fields:
        metadata.append(len(field))
        metadata.extend(field)
    return bytes(metadata)


def create_backend(
    *,
    device_hint: str | None = None,
    service_uuid: str | None = None,
    characteristic_uuid: str | None = None,
) -> BaseBluetoothBackend:
    """Create the best backend for the current runtime."""

    hint = device_hint or os.environ.get("WATCHCOMPANION_DEVICE_HINT")
    uuid = (
        service_uuid
        or os.environ.get("WATCHCOMPANION_SERVICE_UUID")
        or DEFAULT_SERVICE_UUID
    )
    char_uuid = (
        characteristic_uuid
        or os.environ.get("WATCHCOMPANION_CHARACTERISTIC_UUID")
        or DEFAULT_CHARACTERISTIC_UUID
    )

    if _running_on_android():
        try:
            return AndroidBluetoothBackend(
                target_hint=hint,
                service_uuid=uuid,
                characteristic_uuid=char_uuid,
            )
        except BACKEND_INIT_ERRORS as exc:
            logger.warning(
                "Bluetooth backend unavailable, falling back to dummy: %s", exc
            )
            reason = str(exc)
    else:
        reason = "Bluetooth access is only available inside the Android build."

    return DummyBluetoothBackend(
        reason=reason,
        target_hint=hint,
        service_uuid=uuid,
        characteristic_uuid=char_uuid,
    )


def _running_on_android() -> bool:
    """Best-effort detection of the Android runtime."""

    return os.environ.get("ANDROID_ROOT") is not None
