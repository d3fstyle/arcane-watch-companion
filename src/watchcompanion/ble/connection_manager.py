from __future__ import annotations

import logging
import time

from .constants import (
    CCCD_UUID,
    CONNECTION_TIMEOUT_MS,
    REQUESTED_MTU,
    SERVICE_DISCOVERY_TIMEOUT_MS,
    WRITE_TIMEOUT_MS,
    NOTIFY_TIMEOUT_MS,
)

logger = logging.getLogger(__name__)

_write_type_map = {
    "default": 0,
    "no_response": 1,
    "signed": 2,
}


def _running_on_android() -> bool:
    import os
    return os.environ.get("ANDROID_ROOT") is not None


class BleConnectionError(RuntimeError):
    pass


class BleConnectionManager:
    def __init__(self):
        self._gatt = None
        self._state = None
        self._callback = None
        self._connected = False
        self._on_disconnect = None
        self._device_address: str | None = None

    @property
    def is_connected(self) -> bool:
        return self._connected and self._gatt is not None

    @property
    def device_address(self) -> str | None:
        return self._device_address

    def set_disconnect_callback(self, callback) -> None:
        self._on_disconnect = callback
        if self._state is not None:
            self._state.on_disconnect = self._handle_unexpected_disconnect

    def _handle_unexpected_disconnect(self) -> None:
        was_connected = self._connected
        self._connected = False
        if was_connected and callable(self._on_disconnect):
            self._on_disconnect()

    def connect(
        self,
        device_address: str,
        timeout_ms: int = CONNECTION_TIMEOUT_MS,
        *,
        auto_connect: bool = False,
    ) -> None:
        if not _running_on_android():
            raise BleConnectionError("BLE is only available on Android")

        from ..android.ble_bridge import (
            GattOperationState,
            WatchGattCallback,
            connect_gatt,
            get_bluetooth_adapter,
        )

        adapter = get_bluetooth_adapter()
        adapter.cancelDiscovery()

        bonded = adapter.getBondedDevices()
        if bonded is None or bonded.isEmpty():
            raise BleConnectionError("No bonded Bluetooth devices found")

        target = None
        for device in bonded.toArray():
            addr = _safe_get(device.getAddress)
            if addr and addr.lower() == device_address.lower():
                target = device
                break

        if target is None:
            raise BleConnectionError(f"Device {device_address} is not bonded")

        self.close()
        self._device_address = device_address
        self._state = GattOperationState()
        self._state.on_disconnect = self._handle_unexpected_disconnect
        self._callback = WatchGattCallback(self._state)
        self._gatt = connect_gatt(target, self._callback, auto_connect=auto_connect)

        if not self._state.connected.wait(timeout=timeout_ms / 1000):
            self._cleanup()
            raise BleConnectionError("Timed out waiting for BLE connection")

        if self._state.error:
            err = self._state.error
            self._cleanup()
            raise BleConnectionError(err)

        if not self._state.connection_success:
            self._cleanup()
            raise BleConnectionError("BLE connection was not established")

        self._connected = True
        # Reset the connect event so later disconnects can signal waiters again.
        self._state.connected.clear()

    def request_mtu(self, mtu: int = REQUESTED_MTU, timeout_ms: int = WRITE_TIMEOUT_MS) -> int:
        if self._gatt is None:
            raise BleConnectionError("Not connected")

        self._state.mtu_ready.clear()
        self._state.error = None

        if not self._gatt.requestMtu(mtu):
            logger.warning("MTU request could not be started, using default MTU")
            return self._state.negotiated_mtu

        if not self._state.mtu_ready.wait(timeout=timeout_ms / 1000):
            logger.warning("MTU negotiation timed out, using default MTU")
            return self._state.negotiated_mtu

        if self._state.error:
            logger.warning("MTU negotiation error: %s", self._state.error)
            return self._state.negotiated_mtu

        logger.info("Negotiated BLE MTU: %d", self._state.negotiated_mtu)
        return self._state.negotiated_mtu

    def discover_services(self, timeout_ms: int = SERVICE_DISCOVERY_TIMEOUT_MS) -> None:
        if self._gatt is None:
            raise BleConnectionError("Not connected")

        if not self._gatt.discoverServices():
            raise BleConnectionError("Failed to start service discovery")

        if not self._state.services_ready.wait(timeout=timeout_ms / 1000):
            raise BleConnectionError("Timed out waiting for service discovery")

        if self._state.error:
            raise BleConnectionError(self._state.error)

    def get_characteristic(self, service_uuid: str, char_uuid: str):
        if self._gatt is None:
            raise BleConnectionError("Not connected")

        from java.util import UUID as Juuid

        service = self._gatt.getService(Juuid.fromString(service_uuid))
        if service is None:
            raise BleConnectionError(f"Service {service_uuid} not found")

        characteristic = service.getCharacteristic(Juuid.fromString(char_uuid))
        if characteristic is None:
            raise BleConnectionError(f"Characteristic {char_uuid} not found")

        return characteristic

    def write_characteristic(
        self,
        characteristic,
        payload: bytes,
        write_type: str = "default",
        timeout_ms: int = WRITE_TIMEOUT_MS,
    ) -> None:
        if self._gatt is None:
            raise BleConnectionError("Not connected")

        try:
            from android.bluetooth import BluetoothGattCharacteristic
        except ImportError:
            raise BleConnectionError("Android BLE API not available")

        write_type_code = _write_type_map.get(write_type, 0)
        write_type_java = (
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            if write_type_code == 0
            else BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        )

        self._state.write_complete.clear()
        self._state.error = None
        self._state.write_status = None

        characteristic.setWriteType(write_type_java)
        characteristic.setValue(payload)

        if not self._gatt.writeCharacteristic(characteristic):
            raise BleConnectionError("Failed to start characteristic write")

        if write_type == "default":
            if not self._state.write_complete.wait(timeout=timeout_ms / 1000):
                raise BleConnectionError("Timed out waiting for write confirmation")
            if self._state.error:
                raise BleConnectionError(self._state.error)

    def enable_notifications(
        self, characteristic, enable: bool = True, timeout_ms: int = WRITE_TIMEOUT_MS
    ) -> None:
        if self._gatt is None:
            raise BleConnectionError("Not connected")

        from java.util import UUID as Juuid

        if not self._gatt.setCharacteristicNotification(characteristic, enable):
            raise BleConnectionError("Failed to set characteristic notification")

        cccd_uuid = Juuid.fromString(CCCD_UUID)
        descriptor = characteristic.getDescriptor(cccd_uuid)
        if descriptor is None:
            raise BleConnectionError("CCCD descriptor not found")

        value = b"\x01\x00" if enable else b"\x00\x00"
        descriptor.setValue(value)

        self._state.descriptor_write.clear()
        self._state.error = None
        self._state.descriptor_write_status = None

        if not self._gatt.writeDescriptor(descriptor):
            logger.warning("CCCD write failed (notifications might still work)")
            return

        if not self._state.descriptor_write.wait(timeout=timeout_ms / 1000):
            logger.warning("CCCD write timed out (notifications might still work)")
            return

        if self._state.error:
            logger.warning("CCCD write error: %s (notifications might still work)", self._state.error)

    def wait_for_notification(
        self, uuid_filter: str | tuple[str, ...] | None = None, timeout_ms: int = NOTIFY_TIMEOUT_MS
    ) -> tuple[str, bytes]:
        if self._state is None:
            raise BleConnectionError("Not connected")

        deadline = time.monotonic() + timeout_ms / 1000
        while True:
            remaining = (deadline - time.monotonic()) * 1000
            if remaining <= 0:
                raise BleConnectionError("Timed out waiting for notification")

            if self._state.error:
                raise BleConnectionError(self._state.error)

            for key, queue in list(self._state.notify_queues.items()):
                if self._uuid_matches(uuid_filter, key) and queue:
                    value = queue.popleft()
                    return key, value

            self._state.notify_event.clear()
            if not self._state.notify_event.wait(timeout=remaining / 1000):
                continue

    @staticmethod
    def _uuid_matches(uuid_filter: str | tuple[str, ...] | None, uuid_str: str) -> bool:
        if uuid_filter is None:
            return True
        uuid_str_lower = uuid_str.lower()
        if isinstance(uuid_filter, tuple):
            return any(f.lower() in uuid_str_lower for f in uuid_filter)
        return uuid_filter.lower() in uuid_str_lower

    def read_characteristic(
        self, characteristic, timeout_ms: int = WRITE_TIMEOUT_MS
    ) -> bytes:
        if self._gatt is None:
            raise BleConnectionError("Not connected")

        self._state.read_complete.clear()
        self._state.error = None

        if not self._gatt.readCharacteristic(characteristic):
            raise BleConnectionError("Failed to start characteristic read")

        if not self._state.read_complete.wait(timeout=timeout_ms / 1000):
            raise BleConnectionError("Timed out waiting for characteristic read")

        if self._state.error:
            raise BleConnectionError(self._state.error)

        return self._state.read_value

    def request_connection_priority(self, priority: str = "low_power") -> bool:
        if self._gatt is None:
            return False
        from ..android.ble_bridge import request_connection_priority

        return request_connection_priority(self._gatt, priority)

    def disconnect(self) -> None:
        # Suppress unexpected-disconnect callbacks for intentional teardown.
        if self._state is not None:
            self._state.on_disconnect = None
        if self._gatt is not None:
            try:
                self._gatt.disconnect()
            except Exception:
                pass
        self._connected = False

    def close(self) -> None:
        self.disconnect()
        if self._gatt is not None:
            try:
                self._gatt.close()
            except Exception:
                pass
            self._gatt = None
        self._callback = None
        self._state = None

    def _cleanup(self) -> None:
        self.close()


def _safe_get(getter) -> str | None:
    try:
        v = getter()
        return str(v) if v is not None else None
    except Exception:
        return None
