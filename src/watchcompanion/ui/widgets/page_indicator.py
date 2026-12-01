from __future__ import annotations

import toga
from toga.style import Pack
from toga.style.pack import CENTER, COLUMN, ROW

from ..theme import (
    COLOR_ACCENT,
    COLOR_TAB_ACTIVE,
    COLOR_TAB_INACTIVE,
    FONT_CAPTION_SIZE,
    pack_tab_bar,
    pack_tab_button,
)

_TAB_ICONS = ("\u2302", "\u25CE", "\u2261", "\u2699")


class PageIndicator(toga.Box):
    """Bottom navigation bar with icon tabs."""

    def __init__(
        self,
        page_titles: list[str],
        on_page_selected=None,
        style=None,
        **kwargs,
    ):
        super().__init__(style=style or pack_tab_bar(), **kwargs)
        self._titles = page_titles
        self._index = 0
        self._tabs: list[toga.Button] = []
        self._on_page_selected = on_page_selected

        tabs_row = toga.Box(style=Pack(direction=ROW, alignment=CENTER))
        for i, title in enumerate(page_titles):
            tab = toga.Button(
                _TAB_ICONS[i] if i < len(_TAB_ICONS) else "?",
                on_press=self._make_tab_handler(i),
                style=pack_tab_button(active=i == 0),
            )
            self._tabs.append(tab)
            tabs_row.add(tab)
        self.add(tabs_row)

        self.title_label = toga.Label(
            page_titles[0],
            style=Pack(
                font_size=FONT_CAPTION_SIZE,
                color=COLOR_ACCENT,
                text_align="center",
                padding_top=2,
            ),
        )
        self.add(self.title_label)

    def _make_tab_handler(self, index: int):
        def handler(widget):
            if self._on_page_selected:
                self._on_page_selected(index)
        return handler

    def set_active(self, index: int) -> None:
        if index < 0 or index >= len(self._titles):
            return
        self._index = index
        self.title_label.text = self._titles[index]
        for i, tab in enumerate(self._tabs):
            active = i == index
            tab.style.color = COLOR_TAB_ACTIVE if active else COLOR_TAB_INACTIVE

    @property
    def active_index(self) -> int:
        return self._index
