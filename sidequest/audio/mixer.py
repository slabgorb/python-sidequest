"""AudioMixer — pygame.mixer backend with 3 named channels, crossfade, ducking.

Story 5-3: AudioMixer — pygame.mixer, 3 channels, crossfade, ducking
"""

from __future__ import annotations

from pathlib import Path


CHANNEL_NAMES = ("music", "sfx", "ambience")
_CHANNEL_INDICES = {name: i for i, name in enumerate(CHANNEL_NAMES)}


class AudioMixer:
    """Three-channel audio mixer backed by pygame.mixer."""

    def __init__(
        self,
        *,
        ducking_enabled: bool = True,
        duck_level: float = 0.3,
        duck_attack_ms: int = 200,
        duck_release_ms: int = 500,
    ) -> None:
        import pygame.mixer

        self._mixer = pygame.mixer
        self._mixer.init()
        self._mixer.set_num_channels(max(len(CHANNEL_NAMES), 3))

        self.channels: dict[str, object] = {
            name: self._mixer.Channel(idx) for name, idx in _CHANNEL_INDICES.items()
        }

        self.ducking_enabled = ducking_enabled
        self.duck_level = duck_level
        self.duck_attack_ms = duck_attack_ms
        self.duck_release_ms = duck_release_ms

        self._volumes: dict[str, float] = {name: 1.0 for name in CHANNEL_NAMES}
        self._muted: dict[str, bool] = {name: False for name in CHANNEL_NAMES}
        self._master_volume: float = 1.0
        self._playing: dict[str, bool] = {name: False for name in CHANNEL_NAMES}
        self._current_track: dict[str, Path | None] = {
            name: None for name in CHANNEL_NAMES
        }
        self._ducked: bool = False
        self._shutdown: bool = False
        self.crossfade_duration_ms: int = 3000
        self.fade_state: dict | None = None
        self._fade_old_channel: str | None = None
        self._target_volumes: dict[str, float] = {name: 1.0 for name in CHANNEL_NAMES}

    # -- validation helper --------------------------------------------------

    def _require_channel(self, channel: str) -> None:
        if channel not in self.channels:
            raise KeyError(channel)

    # -- volume helpers -----------------------------------------------------

    @property
    def master_volume(self) -> float:
        return self._master_volume

    @master_volume.setter
    def master_volume(self, value: float) -> None:
        self._master_volume = max(0.0, min(1.0, value))
        self._apply_volumes()

    def get_volume(self, channel: str) -> float:
        self._require_channel(channel)
        return self._volumes[channel]

    def set_volume(self, channel: str, volume: float) -> None:
        self._require_channel(channel)
        self._volumes[channel] = max(0.0, min(1.0, volume))
        self._apply_volumes()

    def get_effective_volume(self, channel: str) -> float:
        self._require_channel(channel)
        if self._muted[channel]:
            return 0.0
        vol = self._volumes[channel] * self._master_volume
        if self._ducked and channel in ("music", "ambience"):
            vol = self.duck_level
        return vol

    def _apply_volumes(self) -> None:
        for name in CHANNEL_NAMES:
            self.channels[name].set_volume(self.get_effective_volume(name))

    # -- mute / unmute ------------------------------------------------------

    def is_muted(self, channel: str) -> bool:
        self._require_channel(channel)
        return self._muted[channel]

    def mute(self, channel: str) -> None:
        self._require_channel(channel)
        self._muted[channel] = True
        self._apply_volumes()

    def unmute(self, channel: str) -> None:
        self._require_channel(channel)
        self._muted[channel] = False
        self._apply_volumes()

    # -- playback -----------------------------------------------------------

    def play(
        self,
        *,
        channel: str,
        path: Path,
        loop: bool = False,
        fade_in_ms: int = 0,
    ) -> None:
        self._require_channel(channel)
        sound = self._mixer.Sound(str(path))
        loops = -1 if loop else 0
        self.channels[channel].play(sound, loops=loops)
        self._playing[channel] = True
        self._current_track[channel] = path

        if fade_in_ms > 0:
            self._volumes[channel] = 0.0
            self._target_volumes[channel] = 1.0
            self.fade_state = {
                "direction": "in",
                "channel": channel,
                "duration_ms": fade_in_ms,
                "elapsed_ms": 0,
            }
            self._apply_volumes()

        if channel == "sfx" and self.ducking_enabled:
            self._ducked = True
            self._apply_volumes()

    def stop(self, channel: str, fade_out_ms: int = 0) -> None:
        self._require_channel(channel)
        if fade_out_ms > 0:
            self.fade_state = {
                "direction": "out",
                "channel": channel,
                "duration_ms": fade_out_ms,
                "elapsed_ms": 0,
            }
            return
        self.channels[channel].stop()
        self._playing[channel] = False
        self._current_track[channel] = None

    def stop_all(self) -> None:
        for name in CHANNEL_NAMES:
            self.stop(name)

    def is_playing(self, channel: str) -> bool:
        self._require_channel(channel)
        return self._playing[channel]

    def current_track(self, channel: str) -> Path | None:
        self._require_channel(channel)
        return self._current_track[channel]

    # -- crossfade ----------------------------------------------------------

    def crossfade(
        self,
        *,
        channel: str,
        path: Path,
        duration_ms: int = 3000,
    ) -> None:
        self._require_channel(channel)
        self.crossfade_duration_ms = duration_ms

        if duration_ms == 0 or not self._playing.get(channel):
            # Hard cut or nothing playing — just play immediately
            sound = self._mixer.Sound(str(path))
            self.channels[channel].play(sound)
            self._playing[channel] = True
            self._current_track[channel] = path
            self._volumes[channel] = 1.0
            self._apply_volumes()
            return

        # Start the new track at volume 0, fade in
        sound = self._mixer.Sound(str(path))
        self.channels[channel].play(sound)
        self._playing[channel] = True
        self._current_track[channel] = path
        self._volumes[channel] = 0.0
        self._apply_volumes()

        self.fade_state = {
            "direction": "crossfade",
            "channel": channel,
            "duration_ms": duration_ms,
            "elapsed_ms": 0,
        }

    def update_fade(self, elapsed_ms: int) -> None:
        """Advance the fade envelope by elapsed_ms and update volume."""
        if self.fade_state is None:
            return

        channel = self.fade_state["channel"]
        duration = self.fade_state["duration_ms"]
        self.fade_state["elapsed_ms"] += elapsed_ms
        progress = min(1.0, self.fade_state["elapsed_ms"] / max(1, duration))

        if self.fade_state["direction"] == "crossfade":
            # Fade in the new track
            self._volumes[channel] = progress
            self._apply_volumes()
            if progress >= 1.0:
                self.fade_state = None
        elif self.fade_state["direction"] == "in":
            self._volumes[channel] = progress
            self._apply_volumes()
            if progress >= 1.0:
                self.fade_state = None
        elif self.fade_state["direction"] == "out":
            self._volumes[channel] = 1.0 - progress
            self._apply_volumes()
            if progress >= 1.0:
                self.channels[channel].stop()
                self._playing[channel] = False
                self._current_track[channel] = None
                self._volumes[channel] = 0.0
                self.fade_state = None

    # -- ducking notification -----------------------------------------------

    def notify_channel_done(self, channel: str) -> None:
        self._require_channel(channel)
        self._playing[channel] = False
        if channel == "sfx":
            self._ducked = False
            self._apply_volumes()

    # -- snapshot -----------------------------------------------------------

    def snapshot(self, mood=None):
        """Return a frozen MixerSnapshot of the current mixer state."""
        from sidequest.ui.audio_status import MixerSnapshot

        return MixerSnapshot(
            channel_volumes=dict(self._volumes),
            channel_tracks={ch: self._current_track.get(ch) for ch in CHANNEL_NAMES},
            channel_playing={ch: self._playing.get(ch, False) for ch in CHANNEL_NAMES},
            channel_muted={ch: self._muted.get(ch, False) for ch in CHANNEL_NAMES},
            master_volume=self._master_volume,
            ducked=self._ducked,
            mood=mood,
        )

    # -- shutdown -----------------------------------------------------------

    def shutdown(self) -> None:
        if self._shutdown:
            return
        self._shutdown = True
        self.stop_all()
        self._mixer.quit()
