"""Helpers for the watch-triggered phone locate alarm."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


from .bluetooth import _running_on_android

@dataclass(slots=True)
class LocateServices:
    controller: object
    file_picker: object
    receiver: object


@dataclass(slots=True)
class LocateDeviceController:
    """Coordinates persisted sound selection, looping playback, and stop UI."""

    preference_store: object
    audio_player: object
    notifier: object
    sound_path: str | None = None

    def __post_init__(self) -> None:
        loader = getattr(self.preference_store, "load_locate_sound_path", None)
        self.sound_path = loader() if callable(loader) else None

    def set_sound_path(self, path: str) -> None:
        saver = getattr(self.preference_store, "save_locate_sound_path", None)
        if callable(saver):
            saver(path)
        self.sound_path = path

    def handle_watch_locate_request(self) -> None:
        self.audio_player.start_loop(self.sound_path)
        self.notifier.show_stop_notification(on_stop=self.stop)

    def stop(self) -> None:
        self.audio_player.stop()
        self.notifier.dismiss()


class NullLocateAudioPlayer:
    def start_loop(self, sound_path: str | None) -> None:
        self.sound_path = sound_path

    def stop(self) -> None:
        return None


class NullLocateNotifier:
    def show_stop_notification(self, *, on_stop) -> None:
        self.on_stop = on_stop

    def dismiss(self) -> None:
        return None


class NullWatchLocateReceiver:
    def start(self, on_locate_request) -> None:
        self.on_locate_request = on_locate_request


class NullMp3FilePicker:
    def pick_mp3(self, on_result) -> None:
        self.on_result = on_result


def build_locate_services(*, app, preference_store) -> LocateServices:
    if _running_on_android():  # pragma: no cover - Android only
        from .android_locate import build_android_locate_services

        return build_android_locate_services(app, preference_store)

    controller = LocateDeviceController(
        preference_store=preference_store,
        audio_player=NullLocateAudioPlayer(),
        notifier=NullLocateNotifier(),
    )
    return LocateServices(
        controller=controller,
        file_picker=NullMp3FilePicker(),
        receiver=NullWatchLocateReceiver(),
    )


def format_sound_label(sound_path: str | None) -> str:
    if not sound_path:
        return "Locate sound: not selected"
    return f"Locate sound: {Path(sound_path).name}"
