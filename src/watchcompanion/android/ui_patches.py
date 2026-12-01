"""Runtime patches for Toga Android widgets that ignore dark-theme colors."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _hex_to_android_color(hex_color: str) -> int:
    from android.graphics import Color

    return Color.parseColor(hex_color)


def apply_android_ui_patches() -> None:
    """Apply theme-aware colors to widgets with hardcoded Android defaults."""
    try:
        from android.widget import LinearLayout, TextView
        from toga_android.widgets.detailedlist import DetailedList

        from watchcompanion.ui.theme import (
            COLOR_SURFACE,
            COLOR_TEXT_PRIMARY,
            COLOR_TEXT_SECONDARY,
        )
    except ImportError:
        logger.debug("Android UI patches skipped (not on Android)")
        return

    primary = _hex_to_android_color(COLOR_TEXT_PRIMARY)
    secondary = _hex_to_android_color(COLOR_TEXT_SECONDARY)
    surface = _hex_to_android_color(COLOR_SURFACE)

    original_make_row = DetailedList._make_row

    def patched_make_row(self, container, i, row):
        original_make_row(self, container, i, row)
        row_view = self._linear_layout.getChildAt(i)
        row_view.setBackgroundColor(surface)

        for j in range(row_view.getChildCount()):
            child = row_view.getChildAt(j)
            if not isinstance(child, LinearLayout):
                continue
            for k in range(child.getChildCount()):
                text_view = child.getChildAt(k)
                if isinstance(text_view, TextView):
                    text_view.setTextColor(primary if k == 0 else secondary)

    def patched_clear_selection(self):
        if self._selection is not None:
            self._get_row(self._selection).setBackgroundColor(surface)
            self._selection = None

    def patched_set_selection(self, index):
        patched_clear_selection(self)
        self._get_row(index).setBackgroundColor(self.color_selected)
        self._selection = index

    DetailedList._make_row = patched_make_row
    DetailedList._clear_selection = patched_clear_selection
    DetailedList._set_selection = patched_set_selection
    logger.debug("Applied DetailedList dark-theme color patch")
