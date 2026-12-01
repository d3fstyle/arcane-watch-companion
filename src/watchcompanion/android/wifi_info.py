from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def get_current_wifi_info() -> tuple[str, int] | None:
    """Returns (ssid, frequency_mhz) for the currently connected WiFi, or None.

    Requires android.permission.ACCESS_WIFI_STATE (normal permission).
    """
    try:
        from java import jclass
        from org.beeware.android import MainActivity

        Context = jclass("android.content.Context")
        WifiManager = jclass("android.net.wifi.WifiManager")

        activity = MainActivity.singletonThis
        wifi_manager = activity.getSystemService(Context.WIFI_SERVICE)
        if wifi_manager is None:
            return None

        connection_info = wifi_manager.getConnectionInfo()
        if connection_info is None:
            return None

        ssid = connection_info.getSSID()
        frequency = connection_info.getFrequency()

        if ssid is None or frequency is None or frequency == 0:
            return None

        raw = str(ssid)
        # Android wraps SSID in double quotes — strip them
        if raw.startswith('"') and raw.endswith('"') and len(raw) > 1:
            raw = raw[1:-1]

        if raw == "<unknown ssid>":
            return None

        return (raw, int(frequency))
    except Exception as exc:
        logger.exception("Failed to get WiFi info")
        return None


def is_24ghz(frequency_mhz: int) -> bool:
    """Return True if the given frequency is in the 2.4 GHz band."""
    return 2400 <= frequency_mhz <= 2500
