"""Central theme configuration — edit THEME values below to restyle the app."""

from __future__ import annotations

from toga.style import Pack
from toga.style.pack import CENTER, COLUMN, LEFT, ROW

# ---------------------------------------------------------------------------
# THEME CONFIG — change these hex values to restyle the whole app
# ---------------------------------------------------------------------------

THEME = {
    "accent": "#E53935",
    "accent_dim": "#B71C1C",
    "accent_soft": "#FF5252",
    "background": "#0D0D0D",
    "surface": "#1A1A1A",
    "surface_elevated": "#242424",
    "border": "#333333",
    "text_primary": "#F5F5F5",
    "text_secondary": "#B0B0B0",
    "text_muted": "#666666",
    "success": "#43A047",
    "error": "#EF5350",
    "warning": "#FFB74D",
    "connected": "#66BB6A",
    "disconnected": "#EF5350",
    "disabled": "#555555",
    "tab_active": "#FF5252",
    "tab_inactive": "#B71C1C",
}

# ---------------------------------------------------------------------------
# Derived tokens (prefer editing THEME above)
# ---------------------------------------------------------------------------

COLOR_ACCENT = THEME["accent"]
COLOR_ACCENT_DIM = THEME["accent_dim"]
COLOR_ACCENT_SOFT = THEME["accent_soft"]
COLOR_BACKGROUND = THEME["background"]
COLOR_SURFACE = THEME["surface"]
COLOR_SURFACE_ELEVATED = THEME["surface_elevated"]
COLOR_BORDER = THEME["border"]
COLOR_TEXT_PRIMARY = THEME["text_primary"]
COLOR_TEXT_SECONDARY = THEME["text_secondary"]
COLOR_TEXT_MUTED = THEME["text_muted"]
COLOR_SUCCESS = THEME["success"]
COLOR_ERROR = THEME["error"]
COLOR_WARNING = THEME["warning"]
COLOR_CONNECTED = THEME["connected"]
COLOR_DISCONNECTED = THEME["disconnected"]
COLOR_DISABLED = THEME["disabled"]
COLOR_TAB_ACTIVE = THEME["tab_active"]
COLOR_TAB_INACTIVE = THEME["tab_inactive"]

# Legacy aliases used across screens
COLOR_PRIMARY = COLOR_ACCENT
COLOR_BACKGROUND_LEGACY = COLOR_BACKGROUND

FONT_DISPLAY_SIZE = 22
FONT_TITLE_SIZE = 18
FONT_BODY_SIZE = 14
FONT_SMALL_SIZE = 12
FONT_MONO_SIZE = 12
FONT_CAPTION_SIZE = 11

PADDING_XL = 32
PADDING_LARGE = 24
PADDING_MEDIUM = 16
PADDING_SMALL = 10
PADDING_XS = 6

RADIUS_SECTION = 12


def pack_root(**overrides) -> Pack:
    opts = dict(direction=COLUMN, flex=1, background_color=COLOR_BACKGROUND)
    opts.update(overrides)
    return Pack(**opts)


def pack_screen_content(**overrides) -> Pack:
    opts = dict(
        direction=COLUMN,
        flex=1,
        padding_top=PADDING_MEDIUM,
        padding_bottom=PADDING_MEDIUM,
        padding_left=PADDING_MEDIUM,
        padding_right=PADDING_MEDIUM,
        background_color=COLOR_BACKGROUND,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_section(**overrides) -> Pack:
    opts = dict(
        direction=COLUMN,
        padding_top=PADDING_MEDIUM,
        padding_bottom=PADDING_MEDIUM,
        padding_left=PADDING_MEDIUM,
        padding_right=PADDING_MEDIUM,
        background_color=COLOR_SURFACE,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_section_title(**overrides) -> Pack:
    opts = dict(
        font_size=FONT_BODY_SIZE,
        font_weight="bold",
        color=COLOR_TEXT_PRIMARY,
        padding_bottom=PADDING_XS,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_title(**overrides) -> Pack:
    opts = dict(
        font_size=FONT_TITLE_SIZE,
        font_weight="bold",
        color=COLOR_ACCENT,
        text_align=CENTER,
        padding_bottom=PADDING_SMALL,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_body(**overrides) -> Pack:
    opts = dict(font_size=FONT_BODY_SIZE, color=COLOR_TEXT_PRIMARY)
    opts.update(overrides)
    return Pack(**opts)


def pack_muted(**overrides) -> Pack:
    opts = dict(font_size=FONT_SMALL_SIZE, color=COLOR_TEXT_SECONDARY)
    opts.update(overrides)
    return Pack(**opts)


def pack_primary_button(**overrides) -> Pack:
    opts = dict(
        padding_top=PADDING_SMALL,
        padding_bottom=PADDING_SMALL,
        padding_left=PADDING_MEDIUM,
        padding_right=PADDING_MEDIUM,
        background_color=COLOR_ACCENT,
        color=COLOR_TEXT_PRIMARY,
        font_weight="bold",
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_secondary_button(**overrides) -> Pack:
    opts = dict(
        padding_top=PADDING_SMALL,
        padding_bottom=PADDING_SMALL,
        padding_left=PADDING_MEDIUM,
        padding_right=PADDING_MEDIUM,
        background_color=COLOR_SURFACE_ELEVATED,
        color=COLOR_TEXT_PRIMARY,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_input(**overrides) -> Pack:
    opts = dict(
        flex=1,
        padding_top=PADDING_XS,
        padding_bottom=PADDING_XS,
        padding_left=PADDING_XS,
        padding_right=PADDING_XS,
        background_color=COLOR_SURFACE_ELEVATED,
        color=COLOR_TEXT_PRIMARY,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_row(**overrides) -> Pack:
    opts = dict(direction=ROW, alignment=CENTER)
    opts.update(overrides)
    return Pack(**opts)


def pack_indicator_bar(**overrides) -> Pack:
    opts = dict(
        direction=COLUMN,
        padding_top=PADDING_SMALL,
        padding_bottom=PADDING_SMALL,
        padding_left=PADDING_MEDIUM,
        padding_right=PADDING_MEDIUM,
        background_color=COLOR_SURFACE,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_indicator_dots(**overrides) -> Pack:
    opts = dict(direction=ROW, alignment=CENTER, padding_top=PADDING_XS)
    opts.update(overrides)
    return Pack(**opts)


def pack_tab_bar(**overrides) -> Pack:
    opts = dict(
        direction=COLUMN,
        padding_top=PADDING_XS,
        padding_bottom=PADDING_XS,
        padding_left=PADDING_SMALL,
        padding_right=PADDING_SMALL,
        background_color=COLOR_SURFACE,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_tab_button(*, active: bool = False, **overrides) -> Pack:
    opts = dict(
        flex=1,
        font_size=FONT_TITLE_SIZE,
        color=COLOR_TAB_ACTIVE if active else COLOR_TAB_INACTIVE,
        padding_top=PADDING_XS,
        padding_bottom=PADDING_XS,
        background_color="transparent",
        text_align=CENTER,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_compact_button(**overrides) -> Pack:
    opts = dict(
        padding_top=PADDING_XS,
        padding_bottom=PADDING_XS,
        padding_left=PADDING_SMALL,
        padding_right=PADDING_SMALL,
        background_color=COLOR_SURFACE_ELEVATED,
        color=COLOR_TEXT_PRIMARY,
    )
    opts.update(overrides)
    return Pack(**opts)


def pack_flex_button(**overrides) -> Pack:
    opts = dict(
        flex=1,
        padding_top=PADDING_SMALL,
        padding_bottom=PADDING_SMALL,
        padding_left=PADDING_MEDIUM,
        padding_right=PADDING_MEDIUM,
        background_color=COLOR_SURFACE_ELEVATED,
        color=COLOR_TEXT_PRIMARY,
    )
    opts.update(overrides)
    return Pack(**opts)
