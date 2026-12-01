from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class SoundPlayer:
    def __init__(self, app):
        self._app = app
        self._player = None

    def start_loop(self, sound_path: str | None = None) -> None:
        if _running_on_android():
            self._play_android(sound_path)
        else:
            logger.info("Sound playback not available (non-Android): %s", sound_path)

    def stop(self) -> None:
        if self._player is None:
            return
        stop = getattr(self._player, "stop", None)
        if callable(stop):
            stop()
        release = getattr(self._player, "release", None)
        if callable(release):
            release()
        self._player = None

    def _play_android(self, sound_path: str | None) -> None:
        self.stop()
        try:
            from android.media import AudioAttributes, MediaPlayer, RingtoneManager
            from android.net import Uri

            context = self._app._impl.native.getApplicationContext()

            if sound_path:
                uri = Uri.parse(sound_path)
                player = MediaPlayer()
                player.setAudioAttributes(
                    AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build()
                )
                player.setDataSource(context, uri)
                player.setLooping(True)
                player.prepare()
                player.start()
                self._player = player
                return

            uri = RingtoneManager.getActualDefaultRingtoneUri(
                context, RingtoneManager.TYPE_ALARM
            )
            ringtone = RingtoneManager.getRingtone(context, uri)
            ringtone.setLooping(True)
            ringtone.play()
            self._player = ringtone
        except Exception as exc:
            logger.exception("Failed to play sound: %s", exc)


class NullSoundPlayer(SoundPlayer):
    def start_loop(self, sound_path: str | None = None) -> None:
        pass

    def stop(self) -> None:
        pass


def _running_on_android() -> bool:
    import os
    return os.environ.get("ANDROID_ROOT") is not None
