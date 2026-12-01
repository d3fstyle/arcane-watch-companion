from __future__ import annotations

import socket
import time

from watchcompanion.babymonitor.discovery import (
    DISCOVERY_PORT,
    READY_PREFIX,
    REQUEST_PREFIX,
    DiscoveryListener,
)


def test_discovery_listener_replies():
    replies: list[tuple[str, int]] = []

    def on_request(watch_ip: str):
        replies.append((watch_ip, 8080))
        return "192.168.1.50", 8080

    listener = DiscoveryListener(on_request=on_request)
    listener.start()
    time.sleep(0.1)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        message = f"{REQUEST_PREFIX}192.168.1.99".encode("utf-8")
        sock.sendto(message, ("127.0.0.1", DISCOVERY_PORT))
        sock.settimeout(2.0)
        data, _addr = sock.recvfrom(256)
        text = data.decode("utf-8")
        assert text.startswith(READY_PREFIX)
        assert "192.168.1.50:8080" in text
    finally:
        sock.close()
        listener.stop()

    assert replies == [("192.168.1.99", 8080)]
