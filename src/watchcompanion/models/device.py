from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class ConnectionState(Enum):
    DISCONNECTED = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    DISCONNECTING = auto()
    RECONNECTING = auto()


@dataclass(slots=True)
class PairedDevice:
    address: str
    name: str | None = None

    def label(self) -> str:
        return self.name or self.address
