from __future__ import annotations

import logging

import toga
from toga.style import Pack
from toga.style.pack import COLUMN

from .theme import pack_root
from .widgets.page_indicator import PageIndicator

logger = logging.getLogger(__name__)

_PAGE_DASHBOARD = 0
_PAGE_FILES = 1
_PAGE_BABY = 2
_PAGE_SETTINGS = 3

_PAGE_TITLES = ("Dashboard", "Files", "Baby", "Settings")


class MainWindow:
    def __init__(self, app, controllers):
        self._app = app
        self._controllers = controllers
        self._page_index = _PAGE_DASHBOARD

        from .screens.dashboard_screen import DashboardScreen
        from .screens.file_manager_screen import FileManagerScreen
        from .screens.baby_monitor_screen import BabyMonitorScreen
        from .screens.settings_screen import SettingsScreen

        self.dashboard_screen = DashboardScreen(controllers)
        self.file_manager_screen = FileManagerScreen(controllers)
        self.baby_monitor_screen = BabyMonitorScreen(controllers)
        self.settings_screen = SettingsScreen(controllers)

        self._pages = [
            self._wrap_page(self.dashboard_screen),
            self._wrap_page(self.file_manager_screen),
            self._wrap_page(self.baby_monitor_screen),
            self._wrap_page(self.settings_screen),
        ]

        self.page_indicator = PageIndicator(
            _PAGE_TITLES,
            on_page_selected=self._switch_page,
        )

        self._content = toga.Box(style=Pack(direction=COLUMN, flex=1))
        self._content.add(self._pages[_PAGE_DASHBOARD])

        root = toga.Box(
            style=pack_root(),
            children=[self._content, self.page_indicator],
        )

        self._window = toga.MainWindow(title="Watch Companion")
        self._window.content = root
        self._window.show()

    def _wrap_page(self, screen: toga.Box) -> toga.Box | toga.ScrollContainer:
        # File manager uses flex layout (list fills viewport). ScrollContainer
        # breaks flex sizing on Android and pushes controls off-screen.
        if screen is self.file_manager_screen:
            return screen
        return toga.ScrollContainer(
            content=screen,
            horizontal=False,
            vertical=True,
            style=Pack(flex=1),
        )

    def _switch_page(self, index: int) -> None:
        if index == self._page_index:
            return

        was_files = self._page_index == _PAGE_FILES
        self._page_index = index
        self.page_indicator.set_active(index)

        self._content.remove(self._content.children[0])
        self._content.add(self._pages[index])

        if index == _PAGE_FILES and not was_files:
            self.file_manager_screen.list_current_directory()

    def refresh_files_if_visible(self) -> None:
        if self._page_index == _PAGE_FILES:
            self.file_manager_screen.list_current_directory()
