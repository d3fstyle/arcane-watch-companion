from __future__ import annotations

import toga
from toga.style import Pack
from toga.style.pack import ROW

from ..theme import (
    COLOR_CONNECTED,
    COLOR_DISCONNECTED,
    COLOR_WARNING,
    FONT_BODY_SIZE,
    pack_body,
)


class ConnectionBadge(toga.Box):
    def __init__(self, style=None, **kwargs):
        super().__init__(style=style or Pack(direction=ROW), **kwargs)

        self.dot = toga.Label(
            "●",
            style=Pack(font_size=FONT_BODY_SIZE, color=COLOR_DISCONNECTED),
        )
        self.add(self.dot)

        self.label = toga.Label(
            "Disconnected",
            style=pack_body(padding_left=6),
        )
        self.add(self.label)

    def set_disconnected(self, text: str = "Disconnected") -> None:
        self.dot.style.color = COLOR_DISCONNECTED
        self.label.style.color = COLOR_DISCONNECTED
        self.label.text = text

    def set_connecting(self, text: str = "Connecting...") -> None:
        self.dot.style.color = COLOR_WARNING
        self.label.style.color = COLOR_WARNING
        self.label.text = text

    def set_connected(self, text: str = "Connected") -> None:
        self.dot.style.color = COLOR_CONNECTED
        self.label.style.color = COLOR_CONNECTED
        self.label.text = text
