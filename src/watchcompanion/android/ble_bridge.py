from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field

from android.bluetooth import (
    BluetoothDevice,
    BluetoothGatt,
    BluetoothGattCallback,
    BluetoothGattCharacteristic,
    BluetoothGattDescriptor,
    BluetoothProfile,
)
from java import Override, jarray, jbyte, jint, jvoid, static_proxy
from org.beeware.android import MainActivity


@dataclass
class GattOperationState:
    connected: threading.Event = field(default_factory=threading.Event)
    services_ready: threading.Event = field(default_factory=threading.Event)
    write_complete: threading.Event = field(default_factory=threading.Event)
    descriptor_write: threading.Event = field(default_factory=threading.Event)
    notify_queues: dict[str, deque] = field(default_factory=dict)
    notify_event: threading.Event = field(default_factory=threading.Event)
    read_complete: threading.Event = field(default_factory=threading.Event)
    mtu_ready: threading.Event = field(default_factory=threading.Event)
    error: str | None = None
    write_status: int | None = None
    descriptor_write_status: int | None = None
    connection_status: int | None = None
    read_value: bytes = b""
    negotiated_mtu: int = 23
    connection_success: bool = False
    on_disconnect: object | None = None
    ever_connected: bool = False


class WatchGattCallback(
    static_proxy(BluetoothGattCallback, package="watchcompanion")
):
    def __init__(self, state: GattOperationState):
        super().__init__()
        self.state = state

    @Override(jvoid, [BluetoothGatt, jint, jint])
    def onConnectionStateChange(self, gatt, status, new_state):
        self.state.connection_status = new_state
        if status != 0:
            self.state.error = f"GATT connection failed with status {status}"
            self.state.connection_success = False
        elif new_state == BluetoothProfile.STATE_CONNECTED:
            self.state.connection_success = True
            self.state.ever_connected = True
        elif new_state == BluetoothProfile.STATE_DISCONNECTED:
            was_connected = self.state.ever_connected and self.state.connection_success
            self.state.connection_success = False
            if was_connected and callable(self.state.on_disconnect):
                try:
                    self.state.on_disconnect()
                except Exception:
                    pass
        self.state.connected.set()
        if new_state == BluetoothProfile.STATE_DISCONNECTED:
            self.state.services_ready.set()
            self.state.write_complete.set()
            self.state.descriptor_write.set()
            self.state.notify_event.set()
            self.state.read_complete.set()
            self.state.mtu_ready.set()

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

    @Override(jvoid, [BluetoothGatt, BluetoothGattDescriptor, jint])
    def onDescriptorWrite(self, gatt, descriptor, status):
        self.state.descriptor_write_status = status
        if status != 0:
            self.state.error = f"Descriptor write failed with status {status}"
        self.state.descriptor_write.set()

    @Override(jvoid, [BluetoothGatt, BluetoothGattCharacteristic, jint])
    def onCharacteristicRead(self, gatt, characteristic, status):
        if status != 0:
            self.state.error = f"Characteristic read failed with status {status}"
        else:
            value = characteristic.getValue()
            self.state.read_value = bytes(value) if value is not None else b""
        self.state.read_complete.set()

    @Override(jvoid, [BluetoothGatt, BluetoothGattCharacteristic, jarray(jbyte)])
    def onCharacteristicChanged(self, gatt, characteristic, value):
        uuid_str = str(characteristic.getUuid())
        payload = bytes(value) if value is not None else b""
        queue = self.state.notify_queues.setdefault(uuid_str, deque())
        queue.append(payload)
        self.state.notify_event.set()

    @Override(jvoid, [BluetoothGatt, jint, jint])
    def onMtuChanged(self, gatt, mtu, status):
        if status == 0:
            self.state.negotiated_mtu = mtu
        self.state.mtu_ready.set()


def get_bluetooth_adapter():
    from android.bluetooth import BluetoothAdapter

    adapter = BluetoothAdapter.getDefaultAdapter()
    if adapter is None:
        raise RuntimeError("Bluetooth adapter is not available on this device")
    return adapter


def connect_gatt(device, callback, auto_connect: bool = False) -> BluetoothGatt:
    return device.connectGatt(MainActivity.singletonThis, auto_connect, callback)


def request_connection_priority(gatt, priority: str = "balanced") -> bool:
    """priority: 'balanced' | 'high' | 'low_power'"""
    if gatt is None:
        return False
    priority_map = {
        "balanced": BluetoothGatt.CONNECTION_PRIORITY_BALANCED,
        "high": BluetoothGatt.CONNECTION_PRIORITY_HIGH,
        "low_power": BluetoothGatt.CONNECTION_PRIORITY_LOW_POWER,
    }
    code = priority_map.get(priority, BluetoothGatt.CONNECTION_PRIORITY_BALANCED)
    try:
        return bool(gatt.requestConnectionPriority(code))
    except Exception:
        return False
