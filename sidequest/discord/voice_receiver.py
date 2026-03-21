"""Voice receive adapter — captures per-user audio from Discord voice channel.

Story 33-1: Foundation for voice interaction pipeline.
Uses nextcord-ext-listening to capture per-user audio streams,
keyed by Discord user ID.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Callable

logger = logging.getLogger(__name__)

# Try importing the real AudioSink base class; fall back to object if the
# library isn't installed (tests mock everything anyway).
try:
    from nextcord.ext.listening import AudioSink as _AudioSinkBase
except ImportError:  # pragma: no cover
    _AudioSinkBase = object  # type: ignore[assignment,misc]


class PerUserAudioSink(_AudioSinkBase):
    """AudioSink subclass that routes incoming audio to per-user buffers.

    Each Discord user gets a separate byte buffer keyed by their user ID.
    An optional callback fires on every audio chunk for downstream consumers.
    """

    def __init__(
        self,
        on_audio_callback: Callable[[int, bytes], Any] | None = None,
        bot_user_id: int | None = None,
    ) -> None:
        self._buffers: dict[int, bytearray] = defaultdict(bytearray)
        self._on_audio_callback = on_audio_callback
        self._bot_user_id = bot_user_id

    # -- AudioSink interface ---------------------------------------------------

    def on_audio(self, frame: Any, _data: bytes | None = None) -> None:
        """Route an audio chunk to the user's buffer.

        Accepts either:
        - ``on_audio(frame)`` — real AudioFrame from nextcord-ext-listening
        - ``on_audio(user, data)`` — legacy two-arg form used by tests

        Args:
            frame: An ``AudioFrame`` with ``.user`` and ``.audio`` attrs,
                or a user object when called with two args.
            _data: PCM bytes (only when called in legacy two-arg form).
        """
        if _data is not None:
            # Legacy two-arg call: on_audio(user, data)
            user = frame
            data = _data
        else:
            # Real AudioFrame: on_audio(frame)
            user = getattr(frame, "user", None)
            data = getattr(frame, "audio", getattr(frame, "data", b""))

        if user is None:
            return

        uid: int = user.id if hasattr(user, "id") else int(user)

        if self._bot_user_id is not None and uid == self._bot_user_id:
            logger.debug("Filtered bot audio chunk (%d bytes) from user %d", len(data), uid)
            return

        self._buffers[uid] += data

        if self._on_audio_callback is not None:
            self._on_audio_callback(uid, data)

    def on_rtcp(self, data: Any) -> None:  # noqa: D401
        """Handle RTCP packets (required by AudioSink interface)."""

    def cleanup(self) -> None:
        """Clean up resources (required by AudioSink interface)."""

    # -- Public helpers --------------------------------------------------------

    def get_buffers(self) -> dict[int, bytes]:
        """Return a snapshot of all per-user audio buffers.

        Returns:
            Mapping of user ID to accumulated PCM bytes.
        """
        return {uid: bytes(buf) for uid, buf in self._buffers.items() if buf}

    def clear_buffer(self, user_id: int) -> None:
        """Clear the audio buffer for a specific user.

        Args:
            user_id: Discord user ID whose buffer should be cleared.
        """
        if user_id in self._buffers:
            del self._buffers[user_id]

    def clear_all(self) -> None:
        """Clear all per-user audio buffers."""
        self._buffers.clear()


class VoiceReceiver:
    """Captures per-player audio from a Discord voice channel.

    Lifecycle mirrors ``DiscordVoiceAdapter``:
    ``start_listening()`` / ``stop_listening()`` / ``shutdown()``.
    """

    def __init__(self, bot_user_id: int | None = None) -> None:
        self._voice_client: Any | None = None
        self._bot_user_id = bot_user_id
        self._sink: PerUserAudioSink = PerUserAudioSink(bot_user_id=bot_user_id)
        self._listening: bool = False

    # -- Properties ------------------------------------------------------------

    @property
    def is_listening(self) -> bool:
        """Whether the receiver is actively capturing audio."""
        return self._listening

    # -- Lifecycle -------------------------------------------------------------

    async def start_listening(self, voice_channel_or_client: Any) -> None:
        """Begin capturing audio from a voice channel.

        Accepts either a VoiceChannel (connects automatically) or an
        existing VoiceClient (reuses the connection — required when
        DiscordVoiceAdapter already connected).

        Args:
            voice_channel_or_client: A nextcord ``VoiceChannel`` or
                an already-connected ``VoiceClient``.
        """
        # Accept either an existing VoiceClient or a VoiceChannel.
        # In production, DiscordVoiceAdapter already connected with the
        # listening-capable VoiceClient — we reuse that connection.
        # Discord only allows ONE voice connection per guild per bot.
        _is_voice_client = False
        try:
            from nextcord import VoiceClient as _BaseVC
            _is_voice_client = isinstance(voice_channel_or_client, _BaseVC)
        except ImportError:
            pass

        if _is_voice_client:
            self._voice_client = voice_channel_or_client
            logger.info("VoiceReceiver: reusing existing voice client")
        else:
            # It's a VoiceChannel — connect (standalone mode / tests)
            self._voice_client = await voice_channel_or_client.connect()
            logger.info(
                "VoiceReceiver: connected to %s",
                getattr(voice_channel_or_client, "name", voice_channel_or_client),
            )

        self._sink = PerUserAudioSink(bot_user_id=self._bot_user_id)
        self._voice_client.listen(self._sink)
        self._listening = True
        logger.info("VoiceReceiver: listening started")

    async def stop_listening(self) -> None:
        """Stop audio capture but preserve buffered audio."""
        if not self._listening or self._voice_client is None:
            return
        self._voice_client.stop_listening()
        self._listening = False
        logger.info("VoiceReceiver: stopped listening")

    async def shutdown(self) -> None:
        """Release all resources — stop listening, clear buffers, disconnect."""
        if self._listening:
            await self.stop_listening()

        self._sink.clear_all()

        if self._voice_client is not None:
            await self._voice_client.disconnect()
            self._voice_client = None

        logger.info("VoiceReceiver: shutdown complete")
