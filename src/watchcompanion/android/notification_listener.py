"""Android NotificationListenerService that mirrors phone alerts to the watch."""

from __future__ import annotations

import logging
import threading

logger = logging.getLogger(__name__)

_forward_lock = threading.Lock()
_forward_callback = None
_OWN_PACKAGE = "com.example.watchcompanion"


def set_notification_forwarder(callback) -> None:
    """Register ``callback(app, title, text)`` invoked for each mirrored notification."""
    global _forward_callback
    with _forward_lock:
        _forward_callback = callback


def clear_notification_forwarder() -> None:
    set_notification_forwarder(None)


def is_notification_access_enabled() -> bool:
    try:
        from android.provider import Settings
        from org.beeware.android import MainActivity

        context = MainActivity.singletonThis
        flat = Settings.Secure.getString(
            context.getContentResolver(),
            "enabled_notification_listeners",
        )
        if not flat:
            return False
        component = f"{context.getPackageName()}/watchcompanion.WatchNotificationListener"
        return component in flat or "WatchNotificationListener" in flat
    except Exception:
        logger.exception("Failed to check notification listener access")
        return False


def open_notification_listener_settings() -> None:
    try:
        from android.content import Intent
        from android.provider import Settings
        from org.beeware.android import MainActivity

        intent = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        MainActivity.singletonThis.startActivity(intent)
    except Exception:
        logger.exception("Failed to open notification listener settings")


def _extract_text(extras, *keys: str) -> str:
    if extras is None:
        return ""
    for key in keys:
        try:
            value = extras.getCharSequence(key)
            if value is not None:
                text = str(value).strip()
                if text:
                    return text
        except Exception:
            continue
    return ""


def _should_mirror(sbn) -> bool:
    try:
        from android.app import Notification

        notification = sbn.getNotification()
        if notification is None:
            return False

        package = str(sbn.getPackageName() or "")
        if package == _OWN_PACKAGE:
            return False

        flags = int(notification.flags)
        if flags & Notification.FLAG_ONGOING_EVENT:
            return False
        if flags & Notification.FLAG_GROUP_SUMMARY:
            return False

        return True
    except Exception:
        logger.exception("Failed to evaluate notification for mirroring")
        return False


def _forward(sbn) -> None:
    if not _should_mirror(sbn):
        return

    try:
        from android.app import Notification

        notification = sbn.getNotification()
        extras = notification.extras
        title = _extract_text(extras, Notification.EXTRA_TITLE, Notification.EXTRA_TITLE_BIG)
        text = _extract_text(
            extras,
            Notification.EXTRA_TEXT,
            Notification.EXTRA_BIG_TEXT,
            Notification.EXTRA_INFO_TEXT,
            Notification.EXTRA_SUB_TEXT,
        )
        if not title and not text:
            return

        app = str(sbn.getPackageName() or "android")
        with _forward_lock:
            callback = _forward_callback
        if callback is None:
            return
        callback(app, title or app, text or title)
    except Exception:
        logger.exception("Failed to forward notification to watch")


try:
    from android.service.notification import NotificationListenerService
    from android.service.notification import StatusBarNotification
    from java import Override, jvoid, static_proxy

    class WatchNotificationListener(
        static_proxy(NotificationListenerService, package="watchcompanion")
    ):
        @Override(jvoid, [])
        def onListenerConnected(self):
            logger.info("Notification listener connected")

        @Override(jvoid, [])
        def onListenerDisconnected(self):
            logger.info("Notification listener disconnected")

        @Override(jvoid, [StatusBarNotification])
        def onNotificationPosted(self, sbn):
            _forward(sbn)

        @Override(jvoid, [StatusBarNotification])
        def onNotificationRemoved(self, sbn):
            return

except ImportError:
    # Desktop / unit-test environments do not have the Android runtime.
    WatchNotificationListener = None  # type: ignore[misc, assignment]
