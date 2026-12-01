from __future__ import annotations

from types import SimpleNamespace

from watchcompanion.locate import LocateDeviceController


class FakePreferenceStore:
    def __init__(self, sound_path=None):
        self.sound_path = sound_path
        self.saved = []

    def load_locate_sound_path(self):
        return self.sound_path

    def save_locate_sound_path(self, path):
        self.sound_path = path
        self.saved.append(path)


class FakePlayer:
    def __init__(self):
        self.started = []
        self.stop_calls = 0

    def start_loop(self, sound_path):
        self.started.append(sound_path)

    def stop(self):
        self.stop_calls += 1


class FakeNotifier:
    def __init__(self):
        self.shown = 0
        self.dismissed = 0
        self.callbacks = []

    def show_stop_notification(self, *, on_stop):
        self.shown += 1
        self.callbacks.append(on_stop)

    def dismiss(self):
        self.dismissed += 1


def test_watch_locate_signal_starts_looping_sound_and_notification():
    store = FakePreferenceStore("/music/locate.mp3")
    player = FakePlayer()
    notifier = FakeNotifier()
    controller = LocateDeviceController(
        preference_store=store,
        audio_player=player,
        notifier=notifier,
    )

    controller.handle_watch_locate_request()

    assert player.started == ["/music/locate.mp3"]
    assert notifier.shown == 1


def test_notification_stop_callback_stops_sound_and_dismisses_notification():
    store = FakePreferenceStore("/music/locate.mp3")
    player = FakePlayer()
    notifier = FakeNotifier()
    controller = LocateDeviceController(
        preference_store=store,
        audio_player=player,
        notifier=notifier,
    )

    controller.handle_watch_locate_request()
    notifier.callbacks[0]()

    assert player.stop_calls == 1
    assert notifier.dismissed == 1


def test_select_sound_path_persists_choice():
    store = FakePreferenceStore()
    controller = LocateDeviceController(
        preference_store=store,
        audio_player=SimpleNamespace(),
        notifier=SimpleNamespace(),
    )

    controller.set_sound_path("/music/custom.mp3")

    assert store.saved == ["/music/custom.mp3"]
    assert controller.sound_path == "/music/custom.mp3"
