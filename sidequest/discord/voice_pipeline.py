"""End-to-end voice input pipeline wiring.

Story 33-11: Connects VoiceReceiver -> AudioBuffer -> WhisperTranscriber
-> TranscriptRouter -> Orchestrator into a complete voice input loop.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sidequest.discord.audio_buffer import AudioBuffer
from sidequest.discord.transcript_router import Transcript, TranscriptRouter
from sidequest.discord.voice_receiver import VoiceReceiver

logger = logging.getLogger(__name__)


class VoicePipeline:
    """Wires all voice input components into a complete pipeline.

    Components:
    - VoiceReceiver: captures per-user audio from Discord
    - AudioBuffer: accumulates audio with VAD silence detection
    - WhisperTranscriber: speech-to-text (optional, used when available)
    - TranscriptRouter: maps user IDs to characters and routes to orchestrator

    Args:
        session: MultiplayerSession with player mappings.
        orchestrator: Game orchestrator with handle_player_input().
        bot_user_id: The bot's own Discord user ID for self-hearing prevention.
    """

    def __init__(
        self,
        session: Any,
        orchestrator: Any,
        bot_user_id: int | None = None,
    ) -> None:
        self._session = session
        self._orchestrator = orchestrator
        self._bot_user_id = bot_user_id
        self._active = False

        # Initialize components (not yet started)
        self._receiver = VoiceReceiver(bot_user_id=bot_user_id)
        self._buffer = AudioBuffer(
            on_utterance=self._on_utterance,
            on_batch=self._on_batch,
        )
        self._router = TranscriptRouter(
            session=session,
            orchestrator=orchestrator,
        )
        self._transcriber: Any = None  # Optional, loaded on start

    @property
    def is_active(self) -> bool:
        """Whether the voice input pipeline is active."""
        return self._active

    async def start(self, voice_channel: Any) -> None:
        """Start the voice input pipeline.

        Connects to the voice channel and begins capturing audio.
        Loads the Whisper transcriber if not already loaded.
        Failures are logged but do not propagate — text input continues.

        Args:
            voice_channel: Discord VoiceChannel to listen in.
        """
        try:
            # Load transcriber if not already loaded
            if self._transcriber is None:
                try:
                    from sidequest.discord.whisper_transcriber import WhisperTranscriber
                    self._transcriber = WhisperTranscriber()
                    await self._transcriber.warm_up()
                    logger.info("VoicePipeline: Whisper transcriber loaded")
                except Exception:
                    logger.exception(
                        "VoicePipeline: Whisper transcriber failed to load — "
                        "voice input will capture audio but not transcribe"
                    )

            await self._receiver.start_listening(voice_channel)
            self._active = True
            logger.info("VoicePipeline: active — listening in %s",
                        getattr(voice_channel, "name", voice_channel))
        except Exception:
            logger.exception("VoicePipeline: failed to start voice input")
            self._active = False

    async def shutdown(self) -> None:
        """Shut down all voice input components."""
        self._active = False

        try:
            await self._receiver.shutdown()
        except Exception:
            logger.exception("VoicePipeline: error shutting down receiver")

        if self._transcriber is not None:
            try:
                await self._transcriber.shutdown()
            except Exception:
                logger.exception("VoicePipeline: error shutting down transcriber")

        logger.info("VoicePipeline: shutdown complete")

    # -- Internal callbacks ---------------------------------------------------

    def _on_utterance(self, user_id: int, pcm_bytes: bytes) -> None:
        """Called when AudioBuffer detects a complete utterance."""
        logger.debug("Utterance from user %d (%d bytes)", user_id, len(pcm_bytes))
        # In the full pipeline, this triggers transcription.
        # For now, queue for batch processing.

    def _on_batch(self, utterances: list[tuple[int, bytes]]) -> None:
        """Called when the group debounce window expires."""
        logger.debug("Batch ready: %d utterances", len(utterances))
        # In the full pipeline, this triggers batch transcription + routing.
        # The actual async work is scheduled on the event loop.
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._process_batch(utterances))
        except RuntimeError:
            logger.warning("No running event loop for batch processing")

    async def _process_batch(
        self, utterances: list[tuple[int, bytes]]
    ) -> None:
        """Process a batch of utterances through transcription and routing."""
        transcripts: list[Transcript] = []

        for user_id, pcm_bytes in utterances:
            try:
                if self._transcriber is not None:
                    from sidequest.discord.whisper_transcriber import convert_audio

                    audio = convert_audio(pcm_bytes)
                    transcript = await self._transcriber.transcribe(audio, user_id)
                    if transcript.text.strip():
                        transcripts.append(transcript)
                else:
                    logger.debug("No transcriber — skipping audio from user %d", user_id)
            except Exception:
                logger.exception("Transcription failed for user %d", user_id)

        if transcripts:
            try:
                await self._router.route_batch(transcripts)
            except Exception:
                logger.exception("Routing failed for transcript batch")
