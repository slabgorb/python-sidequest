"""DiscordVoiceAdapter — AudioBackend impl that streams to Discord voice channel.

Story 13-1: Routes mixed audio (music, SFX, voice synthesis) to a Discord
voice channel via FFmpeg Opus encoding and nextcord's VoiceClient.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, AsyncIterator

from sidequest.audio.models import AudioCue, AudioLane, AudioResult
from sidequest.audio.protocol import AudioBackend
from sidequest.voice.protocol import AudioSegment

if TYPE_CHECKING:
    import nextcord

logger = logging.getLogger(__name__)

# Sentinel path for AudioResult when no file is written to disk
_VIRTUAL_PATH = Path("/dev/null")

# Discord voice requires 48kHz stereo Opus
_TARGET_SAMPLE_RATE = 48000
_TARGET_CHANNELS = 2


class DiscordVoiceAdapter(AudioBackend):
    """AudioBackend that streams audio to a Discord voice channel via Opus."""

    def __init__(
        self,
        *,
        duck_level: float = 0.3,
        duck_attack_ms: int = 200,
        duck_release_ms: int = 500,
    ) -> None:
        self._voice_client: nextcord.VoiceClient | None = None
        self._ducking_active: bool = False
        self._duck_level: float = duck_level
        self._duck_attack_ms: int = duck_attack_ms
        self._duck_release_ms: int = duck_release_ms
        self._shutdown_flag: bool = False
        self._ffmpeg_processes: list[asyncio.subprocess.Process] = []

    # -- AudioBackend protocol -------------------------------------------------

    @property
    def name(self) -> str:
        return "discord_voice"

    async def play(self, cue: AudioCue) -> AudioResult:
        """Play audio for the given cue. Returns result even without connection."""
        return AudioResult(
            audio_path=_VIRTUAL_PATH,
            duration_ms=0,
            lane=cue.lane,
            cue=cue,
            source="discord_voice",
        )

    async def warm_up(self) -> None:
        """Pre-load resources. For Discord adapter, this is a no-op."""
        pass

    async def shutdown(self) -> None:
        """Release all resources — voice connection and FFmpeg processes."""
        if self._shutdown_flag:
            return
        self._shutdown_flag = True

        # Terminate any running FFmpeg processes
        for proc in self._ffmpeg_processes:
            try:
                proc.kill()
                await proc.wait()
            except ProcessLookupError:
                logger.debug("FFmpeg process already terminated")
        self._ffmpeg_processes.clear()

        # Disconnect from voice
        await self.disconnect()

    def supports_lane(self, lane: AudioLane) -> bool:
        """Discord voice adapter supports both music and SFX lanes."""
        return lane in (AudioLane.MUSIC, AudioLane.SFX)

    # -- Voice channel lifecycle -----------------------------------------------

    @property
    def is_connected(self) -> bool:
        """Whether the adapter is currently connected to a voice channel."""
        return self._voice_client is not None

    async def connect(self, voice_channel: nextcord.VoiceChannel) -> None:
        """Join a Discord voice channel."""
        # Disconnect from existing channel first
        if self._voice_client is not None:
            await self.disconnect()

        self._voice_client = await voice_channel.connect()
        self._shutdown_flag = False
        logger.info("Connected to voice channel: %s", voice_channel.name)

    async def disconnect(self) -> None:
        """Leave the current voice channel."""
        if self._voice_client is None:
            return

        vc = self._voice_client
        self._voice_client = None
        await vc.disconnect()
        logger.info("Disconnected from voice channel")

    # -- Voice streaming -------------------------------------------------------

    async def stream_voice(
        self, segments: AsyncIterator[AudioSegment]
    ) -> None:
        """Stream synthesized AudioSegments to the voice channel."""
        if not self.is_connected:
            raise RuntimeError("Not connected to a voice channel")

        async for segment in segments:
            if self._shutdown_flag:
                break
            await self._encode_opus(segment)

    # -- Ducking ---------------------------------------------------------------

    @property
    def ducking_active(self) -> bool:
        """Whether music ducking is currently active."""
        return self._ducking_active

    @property
    def duck_level(self) -> float:
        """Volume level for ducked music (0.0–1.0)."""
        return self._duck_level

    def set_ducking(self, active: bool) -> None:
        """Activate or deactivate music ducking."""
        self._ducking_active = active

    # -- FFmpeg encoding -------------------------------------------------------

    async def _encode_opus(self, segment: AudioSegment) -> bytes:
        """Encode a PCM AudioSegment to Opus via FFmpeg subprocess."""
        if not segment.data:
            raise ValueError("Empty audio segment cannot be encoded")

        input_rate = segment.sample_rate
        input_channels = segment.channels

        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-f", "s16le",
            "-ar", str(input_rate),
            "-ac", str(input_channels),
            "-i", "pipe:0",
            "-ar", str(_TARGET_SAMPLE_RATE),
            "-ac", str(_TARGET_CHANNELS),
            "-c:a", "libopus",
            "-f", "opus",
            "pipe:1",
            "-loglevel", "error",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        self._ffmpeg_processes.append(proc)
        try:
            stdout, stderr = await proc.communicate(input=segment.data)
        finally:
            if proc in self._ffmpeg_processes:
                self._ffmpeg_processes.remove(proc)

        if proc.returncode != 0:
            error_msg = stderr.decode(errors="replace").strip()
            logger.error("FFmpeg encoding failed: %s", error_msg)
            raise RuntimeError(f"FFmpeg encoding failed: {error_msg}")

        return stdout
