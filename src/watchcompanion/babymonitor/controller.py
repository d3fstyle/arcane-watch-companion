from __future__ import annotations

import logging
import threading

from .camera_capture import CameraCapture
from .discovery import DiscoveryListener, send_ready_broadcast
from .http_server import BabyMonitorHttpServer
from .session import BabyMonitorSession

logger = logging.getLogger(__name__)

DEFAULT_PORT = 8080


class BabyMonitorController:
    def __init__(self) -> None:
        self._session = BabyMonitorSession()
        self._camera = CameraCapture()
        self._http = BabyMonitorHttpServer(
            self._session,
            get_jpeg_frame=self._get_jpeg_frame,
            on_watch_poll=self._on_watch_poll,
            port=DEFAULT_PORT,
        )
        self._discovery = DiscoveryListener(on_request=self._on_discovery_request)
        self._lock = threading.Lock()
        self._on_status_cb = None
        self._on_error_cb = None

    def set_callbacks(self, *, on_status=None, on_error=None) -> None:
        self._on_status_cb = on_status
        self._on_error_cb = on_error

    @property
    def session(self) -> BabyMonitorSession:
        return self._session

    def start(self, mode: str = "back") -> None:
        with self._lock:
            if self._session.active:
                return
            from .http_server import _detect_local_ip

            self._http.start()
            self._discovery.start()
            phone_ip = _detect_local_ip()
            self._session.start(mode, phone_ip, DEFAULT_PORT)
            self._camera.start(mode)
            send_ready_broadcast(phone_ip, DEFAULT_PORT)
            self._notify_status()

    def stop(self) -> None:
        with self._lock:
            # Tear down symmetrically with start(): stopping only the session
            # and camera left the discovery listener and HTTP server running,
            # so the watch could re-discover and re-activate the session
            # (via POST /api/session/start), appearing to keep transmitting.
            self._session.stop()
            self._camera.stop()
            self._discovery.stop()
            self._http.stop()
            self._notify_status()

    def shutdown(self) -> None:
        self.stop()

    def get_status_text(self) -> str:
        st = self._session.status_dict()
        if not st["active"]:
            return "Idle"
        return (
            f"Streaming ({st['mode']}) — {st['fps']} fps, "
            f"watch={'yes' if st['watch_connected'] else 'no'}"
        )

    def _get_jpeg_frame(self) -> bytes | None:
        return self._camera.get_latest_jpeg()

    def _on_watch_poll(self) -> None:
        self._notify_status()

    def _on_discovery_request(self, watch_ip: str) -> tuple[str, int]:
        from .http_server import _detect_local_ip

        phone_ip = _detect_local_ip(watch_ip)
        logger.info("Watch discovery from %s", watch_ip)
        if not self._session.active:
            return phone_ip, DEFAULT_PORT
        return phone_ip, DEFAULT_PORT

    def _notify_status(self) -> None:
        if self._on_status_cb:
            self._on_status_cb(self.get_status_text())

    def _notify_error(self, message: str) -> None:
        logger.error(message)
        if self._on_error_cb:
            self._on_error_cb(message)
