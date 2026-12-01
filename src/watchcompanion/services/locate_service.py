from __future__ import annotations

import logging

from ..preferences import DevicePreferenceStore

logger = logging.getLogger(__name__)


class LocateService:
    def __init__(self, app, sound_player, preference_store: DevicePreferenceStore):
        self._app = app
        self._sound_player = sound_player
        self._store = preference_store
        self._active = False
        self.sound_path = self._store.load_locate_sound_path()

    def set_sound_path(self, path: str) -> None:
        self.sound_path = path
        self._store.save_locate_sound_path(path)

    def handle_locate_request(self) -> None:
        if self._active:
            return
        self._active = True
        self._sound_player.start_loop(self.sound_path)
        self._show_stop_notification()

    def stop_locate(self) -> None:
        self._active = False
        self._sound_player.stop()
        self._dismiss_notification()

    def _show_stop_notification(self) -> None:
        if not _running_on_android():
            return
        try:
            from android.app import NotificationChannel, NotificationManager
            from android.content import Context
            from androidx.core.app import NotificationCompat

            context = self._app._impl.native.getApplicationContext()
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
                .setSmallIcon(self._app._impl.native.getApplicationInfo().icon)
                .setOngoing(True)
                .setAutoCancel(True)
                .build()
            )
            self._notification_id = 4101
            manager.notify(self._notification_id, notification)
            self._notification_manager = manager
        except Exception as exc:
            logger.exception("Failed to show locate notification: %s", exc)

    def _dismiss_notification(self) -> None:
        if getattr(self, "_notification_manager", None) is not None:
            self._notification_manager.cancel(
                getattr(self, "_notification_id", 4101)
            )


def _running_on_android() -> bool:
    import os
    return os.environ.get("ANDROID_ROOT") is not None
