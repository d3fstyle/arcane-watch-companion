from __future__ import annotations

import logging

import toga
from toga.style import Pack
from toga.style.pack import COLUMN

from ..theme import (
    PADDING_SMALL,
    pack_input,
    pack_secondary_button,
)

logger = logging.getLogger(__name__)

PLACEHOLDER = "Select a smartwatch..."
NO_DEVICES_LABEL = "No paired devices detected"


class DeviceSelector(toga.Box):
    def __init__(self, on_select, on_reset, on_refresh=None, style=None, **kwargs):
        super().__init__(style=style or Pack(direction=COLUMN), **kwargs)

        self._on_select = on_select
        self._on_reset = on_reset
        self._on_refresh = on_refresh
        self._device_lookup: dict[str, object] = {}
        self._suppress_events = False

        self.selector = toga.Selection(
            items=[PLACEHOLDER],
            on_change=self._handle_selection,
            style=pack_input(),
        )
        self.add(self.selector)

        button_box = toga.Box(style=Pack(direction=COLUMN, padding_top=PADDING_SMALL))
        self.reset_button = toga.Button(
            "Reset default device",
            on_press=self._handle_reset,
            enabled=False,
            style=pack_secondary_button(),
        )
        button_box.add(self.reset_button)

        self.refresh_button = toga.Button(
            "Refresh devices",
            on_press=self._handle_refresh,
            style=pack_secondary_button(padding_top=PADDING_SMALL),
        )
        button_box.add(self.refresh_button)
        self.add(button_box)

    def populate(self, devices: list[object]) -> None:
        old_label = self.selector.value
        self._device_lookup = {}
        labels = []

        for device in devices:
            label = self._format_device_label(device)
            labels.append(label)
            self._device_lookup[label] = device

        if not labels:
            items = [NO_DEVICES_LABEL]
        else:
            items = [PLACEHOLDER] + labels

        self._suppress_events = True
        try:
            self.selector.items = items
            if old_label and old_label not in {PLACEHOLDER, NO_DEVICES_LABEL} and old_label in self._device_lookup:
                self.selector.value = old_label
            else:
                self.selector.value = items[0]
        finally:
            self._suppress_events = False

        self.reset_button.enabled = False

    def select_device(self, device) -> None:
        label = self._format_device_label(device)
        if label in self._device_lookup:
            self._suppress_events = True
            try:
                self.selector.value = label
            finally:
                self._suppress_events = False

    def set_enabled(self, enabled: bool) -> None:
        self.selector.enabled = enabled
        self.reset_button.enabled = enabled

    def set_default(self, device) -> None:
        self.select_device(device)
        self.reset_button.enabled = True

    def clear_default(self) -> None:
        self.reset_button.enabled = False

    def _format_device_label(self, device) -> str:
        address = device.address if hasattr(device, "address") else str(device)
        name = device.name if hasattr(device, "name") else None
        if name:
            return f"{name} ({address})"
        return address

    def _handle_selection(self, widget, **_) -> None:
        if self._suppress_events:
            return
        choice = widget.value
        if not choice or choice in {PLACEHOLDER, NO_DEVICES_LABEL}:
            return
        device = self._device_lookup.get(choice)
        if device and self._on_select:
            self._on_select(device)

    def _handle_reset(self, widget) -> None:
        if self._on_reset:
            self._on_reset()

    def _handle_refresh(self, widget) -> None:
        if self._on_refresh:
            self._on_refresh()
