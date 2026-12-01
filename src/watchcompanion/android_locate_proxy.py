"""Android static proxy definitions for locate GATT callbacks."""

from __future__ import annotations

from android.bluetooth import (
    BluetoothDevice,
    BluetoothGattCharacteristic,
    BluetoothGattServer,
    BluetoothGattServerCallback,
)
from java import Override, jarray, jboolean, jbyte, jint, jvoid, static_proxy


class LocateGattServerCallback(
    static_proxy(BluetoothGattServerCallback, package="watchcompanion")
):
    def __init__(self, callback):
        super().__init__()
        self._on_locate_request = callback

    @Override(
        jvoid,
        [
            BluetoothDevice,
            jint,
            BluetoothGattCharacteristic,
            jboolean,
            jboolean,
            jint,
            jarray(jbyte),
        ],
    )
    def onCharacteristicWriteRequest(
        self,
        device,
        request_id,
        characteristic,
        prepared_write,
        response_needed,
        offset,
        value,
    ):
        from . import android_locate

        status = BluetoothGattServer.GATT_REQUEST_NOT_SUPPORTED
        try:
            uuid = characteristic.getUuid()
            if str(uuid) == android_locate.LOCATE_CHARACTERISTIC_UUID:
                raw_value = bytes(value) if value is not None else b""
                handled = android_locate.handle_locate_write(
                    raw_value,
                    self._on_locate_request,
                )
                status = (
                    BluetoothGattServer.GATT_SUCCESS
                    if handled
                    else BluetoothGattServer.GATT_FAILURE
                )
        except Exception:
            android_locate.logger.exception("Failed to handle locate write request")
            status = BluetoothGattServer.GATT_FAILURE

        if response_needed and android_locate._ACTIVE_LOCATE_SERVER is not None:
            android_locate._ACTIVE_LOCATE_SERVER.sendResponse(
                device,
                request_id,
                status,
                offset,
                value,
            )
