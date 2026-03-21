"""DiscordVoiceAdapter — AudioBackend impl that streams to Discord voice channel.

Story 13-1: Routes mixed audio (music, SFX, voice synthesis) to a Discord
voice channel via FFmpeg Opus encoding and nextcord's VoiceClient.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, AsyncIterator

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory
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

# Minimum file size to be valid audio (100 bytes ~ a few samples)
_MIN_AUDIO_BYTES = 100

# PCM format: 16-bit signed integer = 2 bytes per sample
_BYTES_PER_SAMPLE = 2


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
        self.current_mood: MoodCategory | None = None
        self.current_music_track: Path | None = None
        self.fade_state: dict | None = None
        self._fade_active: bool = False

    # -- AudioBackend protocol -------------------------------------------------

    @property
    def name(self) -> str:
        return "discord_voice"

    def _stub_result(self, cue: AudioCue) -> AudioResult:
        """Return a stub AudioResult with no audio (for fallback paths)."""
        return AudioResult(
            audio_path=_VIRTUAL_PATH,
            duration_ms=0,
            lane=cue.lane,
            cue=cue,
            source="discord_voice",
        )

    async def play(self, cue: AudioCue) -> AudioResult:
        """Play audio for the given cue.

        For MUSIC cues with a resolved_path in metadata, loads the file,
        computes duration, updates mood/track state, and encodes to Opus.
        For SFX cues with a resolved_path, loads and encodes the effect.
        Returns a stub result if no file is available or on error.
        """
        resolved = cue.metadata.get("resolved_path")
        if resolved and cue.lane == AudioLane.MUSIC:
            return await self._play_music(cue, Path(resolved))
        if resolved and cue.lane == AudioLane.SFX:
            return await self._play_sfx(cue, Path(resolved))

        return self._stub_result(cue)

    async def _load_and_encode_audio(
        self,
        cue: AudioCue,
        file_path: Path,
        label: str,
        fade_in_ms: int = 0,
        fade_out_ms: int = 0,
    ) -> AudioResult:
        """Shared file-load, validate, encode pipeline for music and SFX."""
        if not file_path.exists():
            return self._stub_result(cue)

        try:
            data = file_path.read_bytes()
        except OSError:
            logger.warning("Failed to read %s file: %s", label, file_path)
            return self._stub_result(cue)

        if len(data) < _MIN_AUDIO_BYTES:
            logger.warning("%s file too small to be valid audio: %s", label, file_path)
            return self._stub_result(cue)

        # Apply fade envelope before encoding
        if fade_in_ms > 0 or fade_out_ms > 0:
            data = self._apply_fade_envelope(data, fade_in_ms, fade_out_ms)

        total_samples = len(data) // (_BYTES_PER_SAMPLE * _TARGET_CHANNELS)
        duration_ms = int((total_samples / _TARGET_SAMPLE_RATE) * 1000)

        if self.is_connected:
            segment = AudioSegment(
                data=data,
                sample_rate=_TARGET_SAMPLE_RATE,
                channels=_TARGET_CHANNELS,
            )
            try:
                await self._encode_opus(segment)
            except RuntimeError:
                logger.warning("Failed to encode %s file: %s", label, file_path)

        return AudioResult(
            audio_path=file_path,
            duration_ms=duration_ms,
            lane=cue.lane,
            cue=cue,
            source="discord_voice",
        )

    async def _play_music(self, cue: AudioCue, file_path: Path) -> AudioResult:
        """Load a music file, update mood state, and encode for playback."""
        # Handle crossfade from previous track
        if self.current_music_track is not None and cue.crossfade_ms > 0:
            await self.crossfade(new_track=file_path, duration_ms=cue.crossfade_ms)

        result = await self._load_and_encode_audio(
            cue, file_path, "music",
            fade_in_ms=cue.fade_in_ms,
            fade_out_ms=cue.fade_out_ms,
        )
        if result.duration_ms > 0:
            self.current_mood = cue.mood
            self.current_music_track = file_path
        return result

    async def _play_sfx(self, cue: AudioCue, file_path: Path) -> AudioResult:
        """Load an SFX file and encode for playback. Does not affect mood state."""
        self.set_ducking(True)
        try:
            return await self._load_and_encode_audio(cue, file_path, "SFX")
        finally:
            self.set_ducking(False)

    async def warm_up(self) -> None:
        """Pre-load resources. For Discord adapter, this is a no-op."""
        pass

    async def shutdown(self) -> None:
        """Release all resources — voice connection, FFmpeg processes, async tasks."""
        if self._shutdown_flag:
            return
        self._shutdown_flag = True
        logger.info("Voice adapter shutdown started")

        # Terminate any running FFmpeg processes with timeout
        for proc in self._ffmpeg_processes:
            try:
                proc.kill()
                await asyncio.wait_for(proc.wait(), timeout=5.0)
                logger.debug("FFmpeg process %s reaped", proc.pid)
            except ProcessLookupError:
                logger.debug("FFmpeg process already terminated")
            except asyncio.TimeoutError:
                logger.warning("FFmpeg process %s did not exit within timeout", proc.pid)
        self._ffmpeg_processes.clear()

        # Clear music state
        self.current_mood = None
        self.current_music_track = None

        # Disconnect from voice (includes VoiceClient cleanup)
        await self.disconnect()
        logger.info("Voice adapter shutdown complete")

    def supports_lane(self, lane: AudioLane) -> bool:
        """Discord voice adapter supports both music and SFX lanes."""
        return lane in (AudioLane.MUSIC, AudioLane.SFX)

    # -- Voice channel lifecycle -----------------------------------------------

    @property
    def is_connected(self) -> bool:
        """Whether the adapter is actually connected to a voice channel."""
        return (
            self._voice_client is not None
            and self._voice_client.is_connected()
        )

    async def connect(self, voice_channel: nextcord.VoiceChannel) -> None:
        """Join a Discord voice channel.

        Uses the listening-capable VoiceClient from nextcord-ext-listening
        so the same connection can be shared with VoiceReceiver for audio
        input. Discord only allows one voice connection per guild per bot.
        """
        # Disconnect from existing channel first
        if self._voice_client is not None:
            await self.disconnect()

        # Use the listening VoiceClient if available — it supports both
        # play() (output) and listen() (input) on the same connection.
        try:
            from nextcord.ext.listening import VoiceClient as ListeningVoiceClient
            self._voice_client = await voice_channel.connect(cls=ListeningVoiceClient)
            logger.info("Connected to voice channel: %s (listening-capable)", voice_channel.name)
        except ImportError:
            self._voice_client = await voice_channel.connect()
            logger.info("Connected to voice channel: %s", voice_channel.name)

        self._shutdown_flag = False

    async def disconnect(self) -> None:
        """Leave the current voice channel and release media resources."""
        if self._voice_client is None:
            return

        vc = self._voice_client
        self._voice_client = None

        # Disconnect the WebSocket/gateway connection
        try:
            await vc.disconnect()
            logger.debug("Voice channel disconnected")
        except Exception:
            logger.warning("Error during voice disconnect", exc_info=True)

        # Release media resources (closes underlying transport/sockets)
        try:
            vc.cleanup()
            logger.debug("VoiceClient cleanup complete")
        except Exception:
            logger.warning("Error during VoiceClient cleanup", exc_info=True)

        logger.info("Disconnected from voice channel")

    # -- Voice streaming -------------------------------------------------------

    async def stream_voice(
        self, segments: AsyncIterator[AudioSegment]
    ) -> None:
        """Stream synthesized AudioSegments to the voice channel."""
        if not self.is_connected:
            raise RuntimeError("Not connected to a voice channel")

        self.set_ducking(True)
        try:
            # Collect all segments into one PCM buffer for playback
            pcm_chunks: list[bytes] = []
            sample_rate = _TARGET_SAMPLE_RATE
            channels = _TARGET_CHANNELS
            async for segment in segments:
                if self._shutdown_flag:
                    break
                if not segment.data:
                    continue
                # Resample to target format if needed
                if segment.sample_rate != _TARGET_SAMPLE_RATE or segment.channels != _TARGET_CHANNELS:
                    resampled = await self._resample_pcm(segment)
                    pcm_chunks.append(resampled)
                else:
                    pcm_chunks.append(segment.data)

            if not pcm_chunks or self._voice_client is None:
                logger.warning("TTS voice: no chunks (%d) or no client (%s)", len(pcm_chunks), self._voice_client)
                return

            combined = b"".join(pcm_chunks)
            logger.warning("TTS voice: playing %d bytes (%d chunks) to voice client", len(combined), len(pcm_chunks))
            await self._play_pcm_to_voice(combined, sample_rate, channels)
            logger.warning("TTS voice: playback complete")
        finally:
            self.set_ducking(False)

    async def _resample_pcm(self, segment: AudioSegment) -> bytes:
        """Resample PCM audio to target sample rate/channels via FFmpeg."""
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-f", "s16le",
            "-ar", str(segment.sample_rate),
            "-ac", str(segment.channels),
            "-i", "pipe:0",
            "-f", "s16le",
            "-ar", str(_TARGET_SAMPLE_RATE),
            "-ac", str(_TARGET_CHANNELS),
            "pipe:1",
            "-loglevel", "error",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate(input=segment.data)
        return stdout

    async def _play_pcm_to_voice(
        self, pcm_data: bytes, sample_rate: int, channels: int
    ) -> None:
        """Play raw PCM audio through the Discord voice client."""
        import io
        import nextcord

        if self._voice_client is None:
            return

        # nextcord expects an AudioSource; use FFmpegPCMAudio with pipe
        audio_source = nextcord.FFmpegPCMAudio(
            io.BytesIO(pcm_data),
            pipe=True,
            options=f"-f s16le -ar {sample_rate} -ac {channels}",
        )

        # Wait for any current playback to finish
        while self._voice_client.is_playing():
            await asyncio.sleep(0.1)

        # Play and wait for completion
        event = asyncio.Event()
        self._voice_client.play(audio_source, after=lambda e: event.set())
        await event.wait()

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

    # -- Crossfade / Fade envelope ---------------------------------------------

    async def crossfade(
        self, *, new_track: Path, duration_ms: int = 3000
    ) -> None:
        """Crossfade from current music track to a new track."""
        self._fade_active = True
        self.fade_state = {
            "direction": "crossfade",
            "duration_ms": duration_ms,
            "old_track": self.current_music_track,
            "new_track": new_track,
        }
        self.current_music_track = new_track

    def _apply_fade_envelope(
        self, data: bytes, fade_in_ms: int = 0, fade_out_ms: int = 0
    ) -> bytes:
        """Apply volume fade envelope to raw PCM 16-bit audio data."""
        if not data or (fade_in_ms <= 0 and fade_out_ms <= 0):
            return data

        import struct

        sample_count = len(data) // _BYTES_PER_SAMPLE
        samples = list(struct.unpack(f"<{sample_count}h", data))
        samples_per_ms = (_TARGET_SAMPLE_RATE * _TARGET_CHANNELS) / 1000

        if fade_in_ms > 0:
            fade_in_samples = int(samples_per_ms * fade_in_ms)
            for i in range(min(fade_in_samples, sample_count)):
                factor = i / fade_in_samples
                samples[i] = int(samples[i] * factor)

        if fade_out_ms > 0:
            fade_out_samples = int(samples_per_ms * fade_out_ms)
            start = max(0, sample_count - fade_out_samples)
            for i in range(start, sample_count):
                remaining = sample_count - i
                factor = remaining / fade_out_samples
                samples[i] = int(samples[i] * factor)

        return struct.pack(f"<{sample_count}h", *samples)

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
