from __future__ import annotations

import json
import logging
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .session import BabyMonitorSession, parse_json_body

logger = logging.getLogger(__name__)

BOUNDARY = b"--arcane-frame"
CONTENT_TYPE = f"multipart/x-mixed-replace; boundary={BOUNDARY.decode('ascii')}"


class BabyMonitorHttpServer:
    def __init__(
        self,
        session: BabyMonitorSession,
        *,
        get_jpeg_frame: Callable[[], bytes | None],
        on_watch_poll: Callable[[], None] | None = None,
        port: int = 8080,
    ) -> None:
        self._session = session
        self._get_jpeg_frame = get_jpeg_frame
        self._on_watch_poll = on_watch_poll
        self._port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._last_frame_time = 0.0
        self._frame_count = 0

    @property
    def port(self) -> int:
        return self._port

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        handler_cls = self._make_handler()
        self._server = ThreadingHTTPServer(("0.0.0.0", self._port), handler_cls)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        logger.info("BabyMonitor HTTP server listening on 0.0.0.0:%s", self._port)

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _make_handler(self):
        session = self._session
        get_jpeg_frame = self._get_jpeg_frame
        on_watch_poll = self._on_watch_poll
        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                logger.debug("HTTP %s", fmt % args)

            def _send_json(self, payload: dict, status: int = 200) -> None:
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            def _read_body(self) -> bytes:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0:
                    return b""
                return self.rfile.read(length)

            def do_OPTIONS(self) -> None:
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()

            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                if path == "/api/session":
                    if on_watch_poll:
                        on_watch_poll()
                    session.mark_watch_connected()
                    self._send_json(session.to_dict())
                    return
                if path == "/api/status":
                    self._send_json(session.status_dict())
                    return
                if path == "/video":
                    self._serve_mjpeg()
                    return
                self.send_error(404)

            def do_POST(self) -> None:
                path = self.path.split("?", 1)[0]
                body = parse_json_body(self._read_body())
                if path == "/api/session/start":
                    mode = body.get("mode", "back")
                    if mode not in ("front", "back"):
                        self._send_json({"error": "invalid mode"}, status=400)
                        return
                    ip = _detect_local_ip()
                    session.start(mode, ip, server_ref._port)
                    self._send_json(session.to_dict())
                    return
                if path == "/api/session/stop":
                    session.stop()
                    self._send_json({"active": False})
                    return
                self.send_error(404)

            def _serve_mjpeg(self) -> None:
                if not session.active:
                    self.send_error(503, "Session not active")
                    return
                session.increment_video_clients(1)
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", CONTENT_TYPE)
                    self.send_header("Cache-Control", "no-cache, no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()

                    while session.active:
                        frame = get_jpeg_frame()
                        if not frame:
                            time.sleep(0.05)
                            continue
                        header = (
                            BOUNDARY + b"\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            + f"Content-Length: {len(frame)}\r\n\r\n".encode("ascii")
                        )
                        try:
                            self.wfile.write(header)
                            self.wfile.write(frame)
                            self.wfile.write(b"\r\n")
                            self.wfile.flush()
                        except (BrokenPipeError, ConnectionResetError, socket.timeout):
                            break
                        server_ref._record_frame()
                        time.sleep(0.12)
                finally:
                    session.increment_video_clients(-1)

        return Handler

    def _record_frame(self) -> None:
        now = time.monotonic()
        self._frame_count += 1
        if now - self._last_frame_time >= 1.0:
            fps = self._frame_count / (now - self._last_frame_time)
            self._session.set_fps(fps)
            self._frame_count = 0
            self._last_frame_time = now


def _detect_local_ip(peer_ip: str | None = None) -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # Prefer selecting the interface that reaches the peer (watch).
            # This avoids returning an IP from another active interface.
            if peer_ip:
                sock.connect((peer_ip, 9))
            else:
                sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        finally:
            sock.close()
    except OSError:
        return "127.0.0.1"
