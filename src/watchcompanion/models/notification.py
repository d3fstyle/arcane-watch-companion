from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass(slots=True)
class NotificationData:
    app: str
    title: str
    text: str
    ts: int = field(default_factory=lambda: int(time.time()))

    def to_json(self) -> str:
        import json
        return json.dumps(
            {"app": self.app, "title": self.title, "text": self.text, "ts": self.ts},
            separators=(",", ":"),
            ensure_ascii=False,
        )

    @classmethod
    def from_json(cls, raw: str) -> NotificationData:
        import json
        data = json.loads(raw)
        return cls(
            app=data.get("app", ""),
            title=data.get("title", ""),
            text=data.get("text", ""),
            ts=data.get("ts", 0),
        )
