from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def running_on_android() -> bool:
    import os
    return os.environ.get("ANDROID_ROOT") is not None


def needs_bluetooth_permissions() -> bool:
    if not running_on_android():
        return False

    from android import Manifest
    from android.content.pm import PackageManager
    from android.os import Build

    if Build.VERSION.SDK_INT < 31:
        return False

    from org.beeware.android import MainActivity
    activity = MainActivity.singletonThis
    required = [
        Manifest.permission.BLUETOOTH_CONNECT,
        Manifest.permission.BLUETOOTH_SCAN,
    ]
    return any(
        activity.checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED
        for p in required
    )


def request_bluetooth_permissions(on_result) -> None:
    from android import Manifest
    from org.beeware.android import MainActivity

    activity = MainActivity.singletonThis
    activity.request_permissions(
        [
            Manifest.permission.BLUETOOTH_CONNECT,
            Manifest.permission.BLUETOOTH_SCAN,
        ],
        on_complete=on_result,
    )


def has_wifi_state_permission() -> bool:
    if not running_on_android():
        return False
    try:
        from android import Manifest
        from android.content.pm import PackageManager
        from org.beeware.android import MainActivity
        activity = MainActivity.singletonThis
        return activity.checkSelfPermission(
            Manifest.permission.ACCESS_WIFI_STATE
        ) == PackageManager.PERMISSION_GRANTED
    except Exception:
        return False


def permissions_granted(permissions: list, results: list) -> bool:
    from android.content.pm import PackageManager
    permission_results = dict(zip(permissions, results))
    return all(
        r == PackageManager.PERMISSION_GRANTED
        for r in permission_results.values()
    )


def request_babymonitor_permissions(on_result) -> None:
    if not running_on_android():
        on_result([], [])
        return

    from android import Manifest
    from org.beeware.android import MainActivity

    activity = MainActivity.singletonThis
    activity.request_permissions(
        [
            Manifest.permission.CAMERA,
        ],
        on_complete=on_result,
    )
