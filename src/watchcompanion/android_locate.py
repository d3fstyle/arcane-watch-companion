"""Android runtime support for the watch-triggered phone locate feature."""

from __future__ import annotations

import logging
from pathlib import Path

from .bluetooth import _running_on_android

LOCATE_SERVICE_UUID = "19B10010-E8F2-537E-4F6C-D104768A1214"
LOCATE_CHARACTERISTIC_UUID = "19B10011-E8F2-537E-4F6C-D104768A1214"
LOCATE_COMMAND_START = 0x01


logger = logging.getLogger(__name__)

_ACTIVE_LOCATE_SERVER = None
_ACTIVE_LOCATE_CALLBACK = None


def handle_locate_write(payload: bytes | bytearray | None, on_locate_request) -> bool:
    if not payload:
        return False
    if payload[0] != LOCATE_COMMAND_START:
        return False
    on_locate_request()
    return True


class AndroidMp3FilePicker:
    def __init__(self, app):
        self.app = app

    def pick_mp3(self, on_result) -> None:  # pragma: no cover - Android only
        from android.app import Activity
        from android.content import Intent

        intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        intent.setType("audio/mpeg")

        def complete(result_code, result_data):
            if result_code != Activity.RESULT_OK or result_data is None:
                on_result(None)
                return

            uri = result_data.getData()
            if uri is None:
                on_result(None)
                return

            flags = result_data.getFlags()
            read_flag = Intent.FLAG_GRANT_READ_URI_PERMISSION
            write_flag = Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            persist_flag = Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
            content_resolver = self.app._impl.native.getContentResolver()
            if flags & persist_flag:
                content_resolver.takePersistableUriPermission(
                    uri,
                    flags & (read_flag | write_flag),
                )
            on_result(str(uri))

        self.app._impl.start_activity(intent, on_complete=complete)


class AndroidLocateAudioPlayer:
    def __init__(self, app):
        self.app = app
        self._player = None

    def start_loop(self, sound_path: str | None) -> None:  # pragma: no cover - Android only
        from android.media import AudioAttributes, MediaPlayer, RingtoneManager
        from android.net import Uri

        self.stop()
        context = self.app._impl.native.getApplicationContext()
        if sound_path:
            uri = Uri.parse(sound_path)
            player = MediaPlayer()
            player.setAudioAttributes(
                AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ALARM)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                .build()
            )
            player.setDataSource(context, uri)
            player.setLooping(True)
            player.prepare()
            player.start()
            self._player = player
            return

        uri = RingtoneManager.getActualDefaultRingtoneUri(
            context,
            RingtoneManager.TYPE_ALARM,
        )
        ringtone = RingtoneManager.getRingtone(context, uri)
        ringtone.setLooping(True)
        ringtone.play()
        self._player = ringtone

    def stop(self) -> None:  # pragma: no cover - Android only
        if self._player is None:
            return
        stop = getattr(self._player, "stop", None)
        if callable(stop):
            stop()
        release = getattr(self._player, "release", None)
        if callable(release):
            release()
        self._player = None


class AndroidLocateNotifier:
    def __init__(self, app):
        self.app = app
        self._notification_manager = None
        self._notification_id = 4101

    def show_stop_notification(self, *, on_stop) -> None:  # pragma: no cover - Android only
        from android.app import NotificationChannel, NotificationManager
        from android.content import Context
        from androidx.core.app import NotificationCompat

        context = self.app._impl.native.getApplicationContext()
        manager = context.getSystemService(Context.NOTIFICATION_SERVICE)
        channel = NotificationChannel(
            "watchcompanion_locate",
            "Locate device",
            NotificationManager.IMPORTANCE_HIGH,
        )
        channel.setDescription("Alerts shown when the watch requests phone location")
        manager.createNotificationChannel(channel)

        notification = (
            NotificationCompat.Builder(context, "watchcompanion_locate")
            .setContentTitle("Watch Companion")
            .setContentText("Phone is ringing. Open the app to stop it.")
            .setSmallIcon(self.app._impl.native.getApplicationInfo().icon)
            .setOngoing(True)
            .setAutoCancel(True)
            .build()
        )
        manager.notify(self._notification_id, notification)
        self._notification_manager = manager
        self._on_stop = on_stop

    def dismiss(self) -> None:  # pragma: no cover - Android only
        if self._notification_manager is not None:
            self._notification_manager.cancel(self._notification_id)


class AndroidWatchLocateReceiver:
    def __init__(self, app):
        self.app = app
        self._server = None
        self._callback = None

    def start(self, on_locate_request) -> None:  # pragma: no cover - Android only
        self.on_locate_request = on_locate_request
        self._server, self._callback = start_locate_gatt_server(
            self.app,
            on_locate_request,
        )


def start_locate_gatt_server(app, on_locate_request):  # pragma: no cover - Android only
    global _ACTIVE_LOCATE_CALLBACK, _ACTIVE_LOCATE_SERVER

    if not _running_on_android():
        raise RuntimeError("Locate GATT server is only available on Android")

    from android.bluetooth import (
        BluetoothGattCharacteristic,
        BluetoothGattService,
        BluetoothManager,
    )
    from android.content import Context
    from java.util import UUID
    from org.beeware.android import MainActivity

    from .android_locate_proxy import LocateGattServerCallback

    service_uuid = UUID.fromString(LOCATE_SERVICE_UUID)
    characteristic_uuid = UUID.fromString(LOCATE_CHARACTERISTIC_UUID)

    context = app._impl.native.getApplicationContext()
    manager = context.getSystemService(Context.BLUETOOTH_SERVICE)
    if manager is None:
        raise RuntimeError("Bluetooth manager is unavailable")
    callback = LocateGattServerCallback(on_locate_request)
    server = manager.openGattServer(MainActivity.singletonThis, callback)
    if server is None:
        raise RuntimeError("Unable to open GATT server")
    _ACTIVE_LOCATE_CALLBACK = callback
    _ACTIVE_LOCATE_SERVER = server

    service = BluetoothGattService(service_uuid, BluetoothGattService.SERVICE_TYPE_PRIMARY)
    characteristic = BluetoothGattCharacteristic(
        characteristic_uuid,
        BluetoothGattCharacteristic.PROPERTY_WRITE
        | BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE,
        BluetoothGattCharacteristic.PERMISSION_WRITE,
    )
    service.addCharacteristic(characteristic)
    if not server.addService(service):
        server.close()
        raise RuntimeError("Unable to add locate GATT service")

    return server, callback


def build_android_locate_services(app, preference_store):
    from .locate import LocateDeviceController, LocateServices

    controller = LocateDeviceController(
        preference_store=preference_store,
        audio_player=AndroidLocateAudioPlayer(app),
        notifier=AndroidLocateNotifier(app),
    )
    return LocateServices(
        controller=controller,
        file_picker=AndroidMp3FilePicker(app),
        receiver=AndroidWatchLocateReceiver(app),
    )


def locate_protocol_summary() -> str:
    return (
        f"service={LOCATE_SERVICE_UUID} characteristic={LOCATE_CHARACTERISTIC_UUID} "
        f"command_start=0x{LOCATE_COMMAND_START:02X}"
    )


__all__ = [
    "AndroidLocateAudioPlayer",
    "AndroidLocateNotifier",
    "AndroidMp3FilePicker",
    "AndroidWatchLocateReceiver",
    "LOCATE_CHARACTERISTIC_UUID",
    "LOCATE_COMMAND_START",
    "LOCATE_SERVICE_UUID",
    "build_android_locate_services",
    "handle_locate_write",
    "locate_protocol_summary",
    "start_locate_gatt_server",
]
