"""Android BLE/GATT helpers for Watch Companion."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from android.bluetooth import (
    BluetoothGatt,
    BluetoothGattCallback,
    BluetoothGattCharacteristic,
    BluetoothProfile,
)
from java import Override, jint, jvoid, static_proxy
from org.beeware.android import MainActivity


@dataclass
class GattOperationState:
    connected: threading.Event
    services_ready: threading.Event
    write_complete: threading.Event
    error: str | None = None
    write_status: int | None = None


class WatchGattCallback(static_proxy(BluetoothGattCallback, package="watchcompanion")):
    def __init__(self, state: GattOperationState):
        super().__init__()
        self.state = state

    @Override(jvoid, [BluetoothGatt, jint, jint])
    def onConnectionStateChange(self, gatt, status, new_state):
        if status != 0:
            self.state.error = f"GATT connection failed with status {status}"
            self.state.connected.set()
            self.state.services_ready.set()
            self.state.write_complete.set()
            return

        if new_state == BluetoothProfile.STATE_CONNECTED:
            self.state.connected.set()
            gatt.discoverServices()
        elif new_state == BluetoothProfile.STATE_DISCONNECTED:
            if self.state.error is None:
                self.state.error = "BLE device disconnected"
            self.state.connected.set()
            self.state.services_ready.set()
            self.state.write_complete.set()

    @Override(jvoid, [BluetoothGatt, jint])
    def onServicesDiscovered(self, gatt, status):
        if status != 0:
            self.state.error = f"Service discovery failed with status {status}"
        self.state.services_ready.set()

    @Override(jvoid, [BluetoothGatt, BluetoothGattCharacteristic, jint])
    def onCharacteristicWrite(self, gatt, characteristic, status):
        self.state.write_status = status
        if status != 0:
            self.state.error = f"Characteristic write failed with status {status}"
            self.state.write_complete.set()


def write_notification(
    *, device, service_uuid, characteristic_uuid, text: str
) -> bool:
    """Send a text notification to the watch."""
    payload = text.encode("utf-8")[:255]
    return write_time_value(
        device=device,
        service_uuid=service_uuid,
        characteristic_uuid=characteristic_uuid,
        payload=payload,
    )


def write_time_value(*, device, service_uuid, characteristic_uuid, payload: bytes) -> str:
    state = GattOperationState(
        connected=threading.Event(),
        services_ready=threading.Event(),
        write_complete=threading.Event(),
    )
    callback = WatchGattCallback(state)
    gatt = None

    try:
        gatt = device.connectGatt(MainActivity.singletonThis, False, callback)

        if not state.connected.wait(timeout=10):
            raise RuntimeError("Timed out waiting for BLE connection")
        if state.error:
            raise RuntimeError(state.error)

        if not state.services_ready.wait(timeout=10):
            raise RuntimeError("Timed out waiting for BLE services")
        if state.error:
            raise RuntimeError(state.error)

        service = gatt.getService(service_uuid)
        if service is None:
            raise RuntimeError(f"BLE service {service_uuid} was not found")

        characteristic = service.getCharacteristic(characteristic_uuid)
        if characteristic is None:
            raise RuntimeError(
                f"BLE characteristic {characteristic_uuid} was not found"
            )

        characteristic.setWriteType(BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        characteristic.setValue(payload)
        if not gatt.writeCharacteristic(characteristic):
            raise RuntimeError("BLE characteristic write could not be started")

        if not state.write_complete.wait(timeout=10):
            raise RuntimeError("Timed out waiting for BLE write completion")
        if state.error:
            raise RuntimeError(state.error)

        name = device.getName()
        return str(name) if name is not None else str(device.getAddress())
    finally:
        if gatt is not None:
            gatt.close()
