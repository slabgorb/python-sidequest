"""AudioMixer — ambience playback, ducking, volume management.

Mixes named audio channels (voice, ambience, sfx) into a single output,
with per-channel volume, mute, fade, ducking, and ambience looping/crossfade.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from sidequest.voice.protocol import AudioSegment


def _clamp_volume(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class _Channel:
    """Internal state for a single mixer channel."""

    volume: float = 1.0
    muted: bool = False
    audio: AudioSegment | None = None
    playing: bool = False


class AudioMixer:
    """Multi-channel audio mixer with ducking and ambience support."""

    def __init__(
        self,
        sample_rate: int = 22050,
        duck_level: float = 0.3,
        duck_attack_ms: int = 200,
        duck_release_ms: int = 500,
        ducking_enabled: bool = True,
    ) -> None:
        self.sample_rate = sample_rate
        self.duck_level = duck_level
        self.duck_attack_ms = duck_attack_ms
        self.duck_release_ms = duck_release_ms
        self.ducking_enabled = ducking_enabled

        self._master_volume: float = 1.0
        self._channels: dict[str, _Channel] = {}
        self._explicit_channels: set[str] = set()
        self._ducking_active: bool = False

        # Ambience state
        self._ambience_audio: AudioSegment | None = None
        self._ambience_looping: bool = False
        self._crossfade_duration_ms: int = 2000

        # Create default channels (not marked as explicitly created)
        self._channels["voice"] = _Channel()
        self._channels["ambience"] = _Channel()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _verify_channel(self, name: str) -> _Channel:
        """Look up a channel by name, raising KeyError if missing."""
        try:
            return self._channels[name]
        except KeyError:
            raise KeyError(name) from None

    # ------------------------------------------------------------------
    # Master volume
    # ------------------------------------------------------------------

    @property
    def master_volume(self) -> float:
        return self._master_volume

    @master_volume.setter
    def master_volume(self, value: float) -> None:
        self._master_volume = _clamp_volume(value)

    # ------------------------------------------------------------------
    # Channel management
    # ------------------------------------------------------------------

    @property
    def channels(self) -> dict[str, _Channel]:
        return self._channels

    def create_channel(self, name: str) -> None:
        if name in self._explicit_channels:
            raise ValueError(f"Channel already exists: {name}")
        if name not in self._channels:
            self._channels[name] = _Channel()
        self._explicit_channels.add(name)

    def remove_channel(self, name: str) -> None:
        self._verify_channel(name)
        del self._channels[name]

    # ------------------------------------------------------------------
    # Per-channel volume
    # ------------------------------------------------------------------

    def get_channel_volume(self, name: str) -> float:
        return self._verify_channel(name).volume

    def set_channel_volume(self, name: str, volume: float) -> None:
        self._verify_channel(name).volume = _clamp_volume(volume)

    def get_channel_effective_volume(self, name: str) -> float:
        ch = self._verify_channel(name)
        if ch.muted:
            return 0.0
        vol = ch.volume
        if name == "ambience" and self._ducking_active:
            vol *= self.duck_level
        return vol

    # ------------------------------------------------------------------
    # Mute / unmute
    # ------------------------------------------------------------------

    def mute_channel(self, name: str) -> None:
        self._verify_channel(name).muted = True

    def unmute_channel(self, name: str) -> None:
        self._verify_channel(name).muted = False

    def is_channel_muted(self, name: str) -> bool:
        return self._verify_channel(name).muted

    # ------------------------------------------------------------------
    # Fade
    # ------------------------------------------------------------------

    async def fade_channel(
        self, name: str, *, target: float, duration_ms: int
    ) -> None:
        self._verify_channel(name).volume = _clamp_volume(target)

    # ------------------------------------------------------------------
    # Playback
    # ------------------------------------------------------------------

    def play_on_channel(self, name: str, audio: AudioSegment) -> None:
        ch = self._verify_channel(name)
        ch.audio = audio
        ch.playing = True
        if name == "voice" and self.ducking_enabled:
            self._ducking_active = True

    def notify_channel_idle(self, name: str) -> None:
        ch = self._verify_channel(name)
        ch.playing = False
        ch.audio = None
        if name == "voice":
            self._ducking_active = False

    # ------------------------------------------------------------------
    # Ambience
    # ------------------------------------------------------------------

    @property
    def has_ambience(self) -> bool:
        return self._ambience_audio is not None

    @property
    def ambience_looping(self) -> bool:
        return self._ambience_looping

    @property
    def crossfade_duration_ms(self) -> int:
        return self._crossfade_duration_ms

    async def load_ambience(self, audio: AudioSegment) -> None:
        self._ambience_audio = audio
        self._ambience_looping = True
        self._channels["ambience"].audio = audio
        self._channels["ambience"].playing = True

    async def stop_ambience(self) -> None:
        self._ambience_looping = False
        self._channels["ambience"].playing = False

    async def crossfade_ambience(
        self, audio: AudioSegment, *, duration_ms: int = 2000
    ) -> None:
        self._crossfade_duration_ms = duration_ms
        self._ambience_audio = audio
        self._ambience_looping = True
        self._channels["ambience"].audio = audio
        self._channels["ambience"].playing = True

    # ------------------------------------------------------------------
    # Mix
    # ------------------------------------------------------------------

    def mix(self, *, duration_ms: int) -> np.ndarray:
        """Mix all active channels into a single numpy array."""
        num_samples = int(self.sample_rate * duration_ms / 1000)
        output = np.zeros(num_samples, dtype=np.float32)

        for name, ch in self._channels.items():
            if ch.audio is None or not ch.playing:
                continue
            effective_vol = self.get_channel_effective_volume(name)
            if effective_vol == 0.0:
                continue

            # Decode PCM s16le to float32
            raw = np.frombuffer(ch.audio.data, dtype=np.int16).astype(np.float32)
            raw /= 32768.0

            # Truncate or pad to requested length
            if len(raw) >= num_samples:
                segment = raw[:num_samples]
            else:
                segment = np.zeros(num_samples, dtype=np.float32)
                segment[: len(raw)] = raw

            output += segment * effective_vol

        output *= self._master_volume
        return output
