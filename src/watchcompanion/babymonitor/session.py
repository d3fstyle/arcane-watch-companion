from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BabyMonitorSession:
    active: bool = False
    mode: str = "back"
    phone_ip: str = ""
    port: int = 8080
    started_at: float = 0.0
    video_clients: int = 0
    watch_connected: bool = False
    fps: float = 0.0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def to_dict(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active": self.active,
                "mode": self.mode,
                "video_url": "/video",
                "phone_ip": self.phone_ip,
                "port": self.port,
            }

    def status_dict(self) -> dict[str, Any]:
        with self._lock:
            uptime = time.monotonic() - self.started_at if self.active and self.started_at else 0.0
            return {
                "active": self.active,
                "mode": self.mode,
                "fps": round(self.fps, 1),
                "video_clients": self.video_clients,
                "watch_connected": self.watch_connected,
                "uptime_sec": round(uptime, 1),
                "phone_ip": self.phone_ip,
                "port": self.port,
            }

    def start(self, mode: str, phone_ip: str, port: int) -> None:
        with self._lock:
            self.active = True
            self.mode = mode
            self.phone_ip = phone_ip
            self.port = port
            self.started_at = time.monotonic()
            self.watch_connected = False

    def stop(self) -> None:
        with self._lock:
            self.active = False
            self.watch_connected = False
            self.fps = 0.0

    def set_fps(self, fps: float) -> None:
        with self._lock:
            self.fps = fps

    def mark_watch_connected(self) -> None:
        with self._lock:
            self.watch_connected = True

    def increment_video_clients(self, delta: int) -> None:
        with self._lock:
            self.video_clients = max(0, self.video_clients + delta)


def parse_json_body(body: bytes) -> dict[str, Any]:
    if not body:
        return {}
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
