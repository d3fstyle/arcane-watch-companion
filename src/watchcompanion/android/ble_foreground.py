"""Foreground service that keeps the BLE companion link alive in the background."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_CHANNEL_ID = "watch_companion_ble"
_NOTIFICATION_ID = 4201
_SERVICE_CLASS = "watchcompanion.BleCompanionService"


def start_ble_foreground_service() -> None:
    try:
        from android.content import Intent
        from android.os import Build
        from org.beeware.android import MainActivity

        context = MainActivity.singletonThis
        intent = Intent()
        intent.setClassName(context, _SERVICE_CLASS)
        if Build.VERSION.SDK_INT >= 26:
            context.startForegroundService(intent)
        else:
            context.startService(intent)
    except Exception:
        logger.exception("Failed to start BLE foreground service")


def stop_ble_foreground_service() -> None:
    try:
        from android.content import Intent
        from org.beeware.android import MainActivity

        context = MainActivity.singletonThis
        intent = Intent()
        intent.setClassName(context, _SERVICE_CLASS)
        context.stopService(intent)
    except Exception:
        logger.exception("Failed to stop BLE foreground service")


def _ensure_channel(context) -> None:
    from android.app import NotificationChannel, NotificationManager
    from android.os import Build

    if Build.VERSION.SDK_INT < 26:
        return
    manager = context.getSystemService(context.NOTIFICATION_SERVICE)
    if manager is None:
        return
    existing = manager.getNotificationChannel(_CHANNEL_ID)
    if existing is not None:
        return
    channel = NotificationChannel(
        _CHANNEL_ID,
        "Watch Companion BLE",
        NotificationManager.IMPORTANCE_LOW,
    )
    channel.setDescription("Keeps the smartwatch Bluetooth link alive")
    manager.createNotificationChannel(channel)


def _build_notification(context):
    from android.app import Notification
    from androidx.core.app import NotificationCompat

    _ensure_channel(context)
    builder = NotificationCompat.Builder(context, _CHANNEL_ID)
    builder.setContentTitle("Watch Companion")
    builder.setContentText("Connected to smartwatch")
    builder.setSmallIcon(context.getApplicationInfo().icon)
    builder.setOngoing(True)
    builder.setPriority(NotificationCompat.PRIORITY_LOW)
    builder.setCategory(Notification.CATEGORY_SERVICE)
    return builder.build()


try:
    from android.app import Service
    from android.content import Intent
    from android.os import Build
    from java import Override, jint, jvoid, static_proxy

    class BleCompanionService(static_proxy(Service, package="watchcompanion")):
        @Override(jvoid, [])
        def onCreate(self):
            super().onCreate()

        @Override(jint, [Intent, jint, jint])
        def onStartCommand(self, intent, flags, start_id):
            try:
                notification = _build_notification(self)
                if Build.VERSION.SDK_INT >= 29:
                    # FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE == 16
                    self.startForeground(int(_NOTIFICATION_ID), notification, 16)
                else:
                    self.startForeground(int(_NOTIFICATION_ID), notification)
            except Exception:
                logger.exception("Failed to enter foreground")
                try:
                    self.startForeground(int(_NOTIFICATION_ID), _build_notification(self))
                except Exception:
                    logger.exception("Foreground fallback failed")
            return Service.START_STICKY

        @Override(jvoid, [])
        def onDestroy(self):
            try:
                self.stopForeground(True)
            except Exception:
                pass
            super().onDestroy()

        def onBind(self, intent):  # noqa: N802 - Android API
            return None

except ImportError:
    BleCompanionService = None  # type: ignore[misc, assignment]
