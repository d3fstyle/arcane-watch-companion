from __future__ import annotations

import logging
import socket
import threading

logger = logging.getLogger(__name__)

DISCOVERY_PORT = 8765
REQUEST_PREFIX = "ARCANE:BABY:REQUEST:"
READY_PREFIX = "ARCANE:BABY:READY:"


class DiscoveryListener:
    """Listens for watch UDP broadcasts and replies with phone IP/port."""

    def __init__(self, *, on_request: callable) -> None:
        self._on_request = on_request
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._sock: socket.socket | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _run(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", DISCOVERY_PORT))
            sock.settimeout(1.0)
            self._sock = sock
            logger.info("Discovery listener on UDP %s", DISCOVERY_PORT)
            while not self._stop.is_set():
                try:
                    data, addr = sock.recvfrom(512)
                except socket.timeout:
                    continue
                except OSError:
                    break
                text = data.decode("utf-8", errors="ignore").strip()
                if not text.startswith(REQUEST_PREFIX):
                    continue
                watch_ip = text[len(REQUEST_PREFIX):].strip()
                phone_ip, http_port = self._on_request(watch_ip)
                if not phone_ip:
                    continue
                reply = f"{READY_PREFIX}{phone_ip}:{http_port}".encode("utf-8")
                try:
                    sock.sendto(reply, addr)
                    logger.info("Discovery reply to %s: %s", addr, reply.decode())
                except OSError as exc:
                    logger.warning("Discovery reply failed: %s", exc)
        finally:
            sock.close()
            self._sock = None


def send_ready_broadcast(phone_ip: str, port: int) -> None:
    """Optional proactive broadcast when phone starts session."""
    message = f"{READY_PREFIX}{phone_ip}:{port}".encode("utf-8")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(message, ("255.255.255.255", DISCOVERY_PORT))
    except OSError as exc:
        logger.debug("Ready broadcast failed: %s", exc)
    finally:
        sock.close()
