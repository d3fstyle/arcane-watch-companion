from __future__ import annotations

import json
import time

from watchcompanion.babymonitor.http_server import BabyMonitorHttpServer
from watchcompanion.babymonitor.session import BabyMonitorSession


def test_session_get_returns_json():
    session = BabyMonitorSession()
    server = BabyMonitorHttpServer(
        session,
        get_jpeg_frame=lambda: b"\xff\xd8\xff",
        port=18080,
    )
    server.start()
    time.sleep(0.2)

    import urllib.request

    with urllib.request.urlopen("http://127.0.0.1:18080/api/session", timeout=3) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    assert payload["active"] is False
    assert payload["video_url"] == "/video"

    server.stop()


def test_session_start_stop():
    session = BabyMonitorSession()
    frames = {"jpeg": None}

    def get_frame():
        return frames["jpeg"]

    server = BabyMonitorHttpServer(
        session,
        get_jpeg_frame=get_frame,
        port=18081,
    )
    server.start()
    time.sleep(0.2)

    import urllib.request

    req = urllib.request.Request(
        "http://127.0.0.1:18081/api/session/start",
        data=json.dumps({"mode": "back"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=3) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    assert payload["active"] is True
    assert payload["mode"] == "back"

    stop_req = urllib.request.Request(
        "http://127.0.0.1:18081/api/session/stop",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(stop_req, timeout=3) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    assert payload["active"] is False

    server.stop()


def test_session_start_rejects_both_mode():
    session = BabyMonitorSession()
    server = BabyMonitorHttpServer(
        session,
        get_jpeg_frame=lambda: b"\xff\xd8\xff",
        port=18082,
    )
    server.start()
    time.sleep(0.2)

    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        "http://127.0.0.1:18082/api/session/start",
        data=json.dumps({"mode": "both"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(req, timeout=3)
        raise AssertionError("Expected HTTP 400 when mode=both is rejected")
    except urllib.error.HTTPError as exc:
        assert exc.code == 400
        payload = json.loads(exc.read().decode("utf-8"))
        assert payload["error"] == "invalid mode"
    finally:
        server.stop()
