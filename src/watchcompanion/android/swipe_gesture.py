"""Horizontal swipe detection for Android native views."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_MIN_SWIPE_DISTANCE = 80
_INTERCEPT_THRESHOLD = 24
_WRAPPED_NATIVE_IDS: set[int] = set()


def _attach_scroll_swipe(scroll_container, on_swipe_left, on_swipe_right, min_distance: int) -> None:
    """Chain horizontal swipe detection with Toga ScrollContainer scrolling."""
    impl = scroll_container._impl
    if impl is None or not hasattr(impl, "vScrollView"):
        raise RuntimeError("ScrollContainer native view not available")

    from android.view import MotionEvent, View
    from java import dynamic_proxy

    v_scroll = impl.vScrollView
    scroll_gate = impl.vScrollListener

    class SwipeTouchListener(dynamic_proxy(View.OnTouchListener)):
        def __init__(self):
            super().__init__()
            self._start_x = 0.0
            self._start_y = 0.0
            self._tracking = False

        def onTouch(self, view, event):
            action = event.getAction()
            if action == MotionEvent.ACTION_DOWN:
                self._start_x = event.getX()
                self._start_y = event.getY()
                self._tracking = True
            elif action == MotionEvent.ACTION_MOVE and self._tracking:
                dx = abs(event.getX() - self._start_x)
                dy = abs(event.getY() - self._start_y)
                if dy > dx and dy >= _INTERCEPT_THRESHOLD:
                    self._tracking = False
            elif action == MotionEvent.ACTION_UP and self._tracking:
                dx = event.getX() - self._start_x
                dy = event.getY() - self._start_y
                self._tracking = False
                if abs(dx) > abs(dy) and abs(dx) >= min_distance:
                    if dx < 0:
                        on_swipe_left()
                    else:
                        on_swipe_right()
                    return True

            if action in (MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP):
                self._tracking = False

            if scroll_gate.is_scrolling_enabled:
                return view.onTouchEvent(event)
            return True

    v_scroll.setOnTouchListener(SwipeTouchListener())


def _attach_simple_swipe(widget, on_swipe_left, on_swipe_right, min_distance: int) -> None:
    impl = getattr(widget, "_impl", None)
    if impl is None or impl.native is None:
        raise RuntimeError("Widget native view not available")

    from android.view import MotionEvent, View
    from java import dynamic_proxy

    class SwipeTouchListener(dynamic_proxy(View.OnTouchListener)):
        def __init__(self):
            super().__init__()
            self._start_x = 0.0
            self._start_y = 0.0
            self._tracking = False

        def onTouch(self, view, event):
            action = event.getAction()
            if action == MotionEvent.ACTION_DOWN:
                self._start_x = event.getX()
                self._start_y = event.getY()
                self._tracking = True
                return True

            if action == MotionEvent.ACTION_UP and self._tracking:
                dx = event.getX() - self._start_x
                dy = event.getY() - self._start_y
                self._tracking = False
                if abs(dx) > abs(dy) and abs(dx) >= min_distance:
                    if dx < 0:
                        on_swipe_left()
                    else:
                        on_swipe_right()
                    return True

            if action in (MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP):
                self._tracking = False
            return False

    impl.native.setOnTouchListener(SwipeTouchListener())


def _get_swipe_frame_layout_class():
    from android.view import MotionEvent
    from android.widget import FrameLayout
    from java import Override, jboolean, static_proxy

    class SwipeFrameLayout(static_proxy(
        FrameLayout,
        package="watchcompanion",
    )):
        def __init__(self, context):
            super().__init__(context)
            self._start_x = 0.0
            self._start_y = 0.0
            self._tracking = False
            self._intercepting = False
            self._on_swipe_left = None
            self._on_swipe_right = None
            self._min_distance = _MIN_SWIPE_DISTANCE

        def configure(self, on_swipe_left, on_swipe_right, min_distance: int) -> None:
            self._on_swipe_left = on_swipe_left
            self._on_swipe_right = on_swipe_right
            self._min_distance = min_distance

        @Override(jboolean, [MotionEvent])
        def onInterceptTouchEvent(self, event):
            action = event.getAction()
            if action == MotionEvent.ACTION_DOWN:
                self._start_x = event.getX()
                self._start_y = event.getY()
                self._tracking = True
                self._intercepting = False
                return False

            if action == MotionEvent.ACTION_MOVE and self._tracking:
                dx = event.getX() - self._start_x
                dy = event.getY() - self._start_y
                if abs(dx) > abs(dy) and abs(dx) >= _INTERCEPT_THRESHOLD:
                    self._intercepting = True
                    return True
                if abs(dy) > abs(dx) and abs(dy) >= _INTERCEPT_THRESHOLD:
                    self._tracking = False
            return False

        @Override(jboolean, [MotionEvent])
        def onTouchEvent(self, event):
            action = event.getAction()
            if action == MotionEvent.ACTION_UP and self._tracking and self._intercepting:
                dx = event.getX() - self._start_x
                dy = event.getY() - self._start_y
                self._tracking = False
                self._intercepting = False
                if abs(dx) > abs(dy) and abs(dx) >= self._min_distance:
                    if dx < 0 and self._on_swipe_left:
                        self._on_swipe_left()
                    elif dx > 0 and self._on_swipe_right:
                        self._on_swipe_right()
                return True

            if action in (MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_UP):
                self._tracking = False
                self._intercepting = False
            return self._intercepting

    return SwipeFrameLayout


_SWIPE_FRAME_LAYOUT = None


def _swipe_frame_layout():
    global _SWIPE_FRAME_LAYOUT
    if _SWIPE_FRAME_LAYOUT is None:
        _SWIPE_FRAME_LAYOUT = _get_swipe_frame_layout_class()
    return _SWIPE_FRAME_LAYOUT


def _wrap_window_content(toga_window, on_swipe_left, on_swipe_right, min_distance: int) -> None:
    impl = toga_window._impl
    if impl is None or not hasattr(impl, "native_content"):
        raise RuntimeError("Window native content not available")

    from android.widget import FrameLayout

    native = impl.native_content
    native_id = id(native)
    if native_id in _WRAPPED_NATIVE_IDS:
        return

    parent = native.getParent()
    if parent is None:
        raise RuntimeError("Window content not attached to hierarchy yet")

    SwipeFrameLayout = _swipe_frame_layout()
    swipe_layout = SwipeFrameLayout(native.getContext())
    swipe_layout.configure(on_swipe_left, on_swipe_right, min_distance)

    index = parent.indexOfChild(native)
    layout_params = native.getLayoutParams()

    try:
        parent.removeViewAt(index)
        swipe_layout.addView(
            native,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
            ),
        )
        parent.addView(swipe_layout, index, layout_params)
    except Exception:
        if native.getParent() is None:
            parent.addView(native, index, layout_params)
        raise

    _WRAPPED_NATIVE_IDS.add(native_id)
    logger.info("Swipe wrapper installed on window content")


def install_swipe_navigation(
    toga_window,
    scroll_pages,
    header_widget,
    on_swipe_left,
    on_swipe_right,
    min_distance: int = _MIN_SWIPE_DISTANCE,
) -> None:
    """Install horizontal page navigation on Android."""
    try:
        _wrap_window_content(toga_window, on_swipe_left, on_swipe_right, min_distance)
    except Exception:
        logger.exception("Window swipe wrapper failed, falling back to per-widget listeners")

    for page in scroll_pages:
        try:
            _attach_scroll_swipe(page, on_swipe_left, on_swipe_right, min_distance)
        except Exception:
            logger.exception("Failed to attach swipe to scroll page")

    if header_widget is not None:
        try:
            _attach_simple_swipe(header_widget, on_swipe_left, on_swipe_right, min_distance)
        except Exception:
            logger.exception("Failed to attach swipe to page header")


def attach_swipe_gesture(widget, on_swipe_left, on_swipe_right, min_distance: int = _MIN_SWIPE_DISTANCE) -> None:
    """Backward-compatible entry point used by older call sites."""
    impl = getattr(widget, "_impl", None)
    if impl is not None and hasattr(impl, "vScrollView"):
        _attach_scroll_swipe(widget, on_swipe_left, on_swipe_right, min_distance)
        return
    _attach_simple_swipe(widget, on_swipe_left, on_swipe_right, min_distance)
