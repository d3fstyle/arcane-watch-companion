from __future__ import annotations

import runpy
import sys
from types import ModuleType, SimpleNamespace


def test_main_module_starts_toga_app_loop(monkeypatch):
    started = []

    class FakeApp:
        def main_loop(self):
            started.append(True)

    fake_app_module = ModuleType("watchcompanion.app")
    fake_app_module.main = lambda: FakeApp()

    monkeypatch.setitem(sys.modules, "watchcompanion.app", fake_app_module)

    runpy.run_module("watchcompanion.__main__", run_name="__main__")

    assert started == [True]
