"""Discord bot for Sidequest."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from sidequest.discord.channel_mirror import ChannelMirror
from sidequest.discord.character_create import CharacterCreationDM
from sidequest.game.character_builder import BuilderState
from sidequest.discord.character_select import CharacterSelector  # noqa: F401 — wired import, used by tests
from sidequest.discord.commands import character_command, drop_command, equip_command, help_command, inventory_command, map_command, save_command, shop_command, start_command, stats_command, use_command, volume_command
from sidequest.discord.session_recovery import recover_session
from sidequest.game.multiplayer_session import MultiplayerSession, TurnStatus
from sidequest.game.turn_manager import InvalidTurnAction
from sidequest.scene_interpreter import _MECHANICS_PATTERN, _strip_mechanics

if TYPE_CHECKING:
    import discord as _nextcord_typing

    from sidequest.discord.voice_adapter import DiscordVoiceAdapter
    from sidequest.game.character import Character
    from sidequest.orchestrator import Orchestrator

logger = logging.getLogger(__name__)

# Patterns for extracting combat status from narrator response
_BRACKET_CONTENT = re.compile(r'\[([^\]]+)\]')
_TURN_MARKER = re.compile(r"^([A-Z]+(?:'S)?)\s+TURN\s*$", re.IGNORECASE | re.MULTILINE)
_HP_FIELD = re.compile(r'(\w+):\s*(\d+)\s*→\s*(\d+)\s*HP', re.IGNORECASE)


def _is_combat_response(text: str) -> bool:
    """Detect if a narrator response contains combat mechanics."""
    return bool(_BRACKET_CONTENT.search(text) and _HP_FIELD.search(text))


def _extract_combat_fields(text: str) -> tuple[list[tuple[str, str]], str | None]:
    """Extract HP/status fields and turn marker from combat response.

    Returns (fields, turn_footer) where fields are (name, value) pairs
    for embed inline fields and turn_footer is the turn prompt or None.
    """
    fields: list[tuple[str, str]] = []
    seen_names: set[str] = set()

    # Extract HP changes from brackets
    for bracket in _BRACKET_CONTENT.findall(text):
        for match in _HP_FIELD.finditer(bracket):
            name = match.group(1)
            if name not in seen_names:
                old_hp, new_hp = int(match.group(2)), int(match.group(3))
                delta = new_hp - old_hp
                arrow = f"{old_hp} → {new_hp} HP"
                if delta < 0:
                    arrow += f" ({delta})"
                elif delta > 0:
                    arrow += f" (+{delta})"
                fields.append((name, arrow))
                seen_names.add(name)

    # Extract turn marker
    turn_footer = None
    turn_match = _TURN_MARKER.search(text)
    if turn_match:
        whose = turn_match.group(1)
        turn_footer = f"{whose} TURN — Your move."

    return fields, turn_footer

DEFAULT_TIMEOUT_ACTION = "wait and observe"
EMBED_DESCRIPTION_LIMIT = 4096
# Discord message content limit (plain text, not embeds)
_CONTENT_LIMIT = 2000


def _split_at_paragraphs(text: str, limit: int) -> list[str]:
    """Split text at paragraph boundaries to fit within Discord's content limit."""
    if len(text) <= limit:
        return [text]

    chunks = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break

        # Try to split at a paragraph break (double newline)
        split_at = remaining.rfind("\n\n", 0, limit)
        if split_at == -1:
            # Fall back to single newline
            split_at = remaining.rfind("\n", 0, limit)
        if split_at == -1:
            # Fall back to last space
            split_at = remaining.rfind(" ", 0, limit)
        if split_at == -1:
            # Hard split
            split_at = limit

        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()

    return chunks


# Estimated TTS speed: ~150ms per word
_MS_PER_WORD = 150


async def _send_voice_synced(channel, text: str, limit: int = _CONTENT_LIMIT) -> None:
    """Send *text* in sentence-sized chunks with TTS-paced delays.

    Each sentence is sent as a separate message, with a delay proportional
    to the word count (~150ms per word) so the text reveal roughly matches
    voice playback speed.
    """
    from sidequest.voice.segmenter import SentenceSegmenter

    segmenter = SentenceSegmenter()
    sentences = segmenter.segment(text)
    if not sentences:
        return

    for sentence in sentences:
        # Still respect Discord's content limit per message
        chunks = _split_at_paragraphs(sentence, limit)
        for chunk in chunks:
            await channel.send(content=chunk)
        # Delay proportional to word count
        word_count = len(sentence.split())
        delay_s = word_count * _MS_PER_WORD / 1000.0
        await asyncio.sleep(delay_s)


class _ChannelUser:
    """Adapts a DM channel + author so CharacterCreationDM can send via channel."""

    def __init__(self, channel, author):
        self.id = author.id
        self.display_name = author.display_name
        self.send = channel.send


class SidequestBot(commands.Bot):
    """Discord bot that runs Sidequest games in Discord channels."""

    def __init__(self, *, game_channel_name: str | None = None, **kwargs):
        intents = discord.Intents.default()
        intents.guilds = True
        intents.guild_messages = True
        intents.dm_messages = True
        intents.message_content = True
        intents.members = True
        intents.reactions = True
        intents.voice_states = True
        super().__init__(command_prefix="!", intents=intents, **kwargs)
        self.players: set[int] = set()
        self.join_message_id: int | None = None
        self._user_override = None
        self.multiplayer_session: MultiplayerSession | None = None
        self.party_channel = None
        self.turn_timeout: int | float = 60
        self.orchestrator: Orchestrator | None = None
        self.game_channel = None
        self.game_channel_name: str | None = game_channel_name
        self.voice_adapter: DiscordVoiceAdapter | None = None
        self.voice_pipeline: Any = None  # VoicePipeline for voice input
        self._guilds_override: list | None = None
        self.channel_mirror: ChannelMirror | None = None
        self._creation_flows: dict[int, CharacterCreationDM] = {}
        self._creation_failed: set[int] = set()  # users whose creation DM failed — don't retry
        self._register_slash_commands()

    def _register_slash_commands(self) -> None:
        """Register slash commands: /start, /load, /save, /map, /help, /inventory, /stats, /shop, /equip, /use, /drop, /volume."""

        async def _handle_load(interaction: discord.Interaction, save_name: str = "latest"):
            if self.orchestrator is None or self.orchestrator.save_dir is None:
                await interaction.response.send_message("No game session active.")
                return
            await start_command(
                interaction,
                saves_dir=self.orchestrator.save_dir,
                save_name=save_name,
            )

        @self.tree.command(name="start", description="Load a saved game session (alias: /load)")
        async def _start(interaction: discord.Interaction, save_name: str = "latest"):
            await _handle_load(interaction, save_name)

        @self.tree.command(name="load", description="Load a saved game session (alias: /start)")
        async def _load(interaction: discord.Interaction, save_name: str = "latest"):
            await _handle_load(interaction, save_name)

        @self.tree.command(name="save", description="Save the current game")
        async def _save(interaction: discord.Interaction, save_name: str = "latest"):
            if self.orchestrator is None or self.orchestrator.save_dir is None:
                await interaction.response.send_message("No game session active.")
                return
            await save_command(
                interaction,
                state=self.orchestrator.state,
                saves_dir=self.orchestrator.save_dir,
                save_name=save_name,
            )

        @self.tree.command(name="map", description="Show current area map")
        async def _map(interaction: discord.Interaction):
            if self.orchestrator is None:
                await interaction.response.send_message("No game session active.")
                return
            await map_command(
                interaction,
                state=self.orchestrator.state,
                cartography=(
                    self.orchestrator.genre_pack.cartography
                    if self.orchestrator.genre_pack
                    else None
                ),
                render_queue=self.orchestrator.render_queue,
                genre_slug=self.orchestrator.state.genre_slug,
                world_slug=self.orchestrator.state.world_slug,
            )

        @self.tree.command(name="help", description="Show help and game info")
        async def _help(interaction: discord.Interaction):
            session_active = self.multiplayer_session is not None
            kwargs = {"session_active": session_active}
            if session_active:
                kwargs["player_count"] = len(self.multiplayer_session.players)
                kwargs["turn_number"] = self.multiplayer_session.turn_number
            await help_command(interaction, **kwargs)

        @self.tree.command(name="inventory", description="Show your character inventory")
        async def _inventory(interaction: discord.Interaction):
            state = self.orchestrator.state if self.orchestrator else None
            await inventory_command(interaction, state=state)

        @self.tree.command(name="character", description="Show your character sheet")
        async def _character(interaction: discord.Interaction):
            state = self.orchestrator.state if self.orchestrator else None
            await character_command(interaction, state=state)

        @self.tree.command(name="shop", description="Browse a merchant's wares")
        async def _shop(interaction: discord.Interaction, merchant_name: str):
            state = self.orchestrator.state if self.orchestrator else None
            await shop_command(interaction, state=state, merchant_name=merchant_name)

        @self.tree.command(name="stats", description="Show session statistics")
        async def _stats(interaction: discord.Interaction):
            if self.multiplayer_session is None:
                await stats_command(interaction, stats=None)
                return
            await stats_command(
                interaction,
                stats=getattr(self.multiplayer_session, "stats", None),
                players=self.multiplayer_session.players,
            )

        @self.tree.command(name="equip", description="Equip a weapon or armor")
        async def _equip(interaction: discord.Interaction, item_name: str):
            state = self.orchestrator.state if self.orchestrator else None
            await equip_command(interaction, state=state, item_name=item_name)

        @self.tree.command(name="use", description="Use or consume an item")
        async def _use(interaction: discord.Interaction, item_name: str):
            state = self.orchestrator.state if self.orchestrator else None
            await use_command(interaction, state=state, item_name=item_name)

        @self.tree.command(name="drop", description="Drop an item from your inventory")
        async def _drop(interaction: discord.Interaction, item_name: str):
            state = self.orchestrator.state if self.orchestrator else None
            await drop_command(interaction, state=state, item_name=item_name)

        @self.tree.command(name="volume", description="Set background music volume")
        async def _volume(interaction: discord.Interaction, channel: str = None, level: int = None):
            mixer = None
            if self.orchestrator is not None:
                mixer = getattr(self.orchestrator, "audio_mixer", None)
            if mixer is None:
                await interaction.response.send_message("No audio mixer active.")
                return
            await volume_command(interaction, mixer=mixer, channel=channel, level=level)

    @property
    def user(self):
        """Return the connected client user, or a test override if set."""
        if self._user_override is not None:
            return self._user_override
        return self._connection.user

    @user.setter
    def user(self, value):
        self._user_override = value

    @property
    def guilds(self):
        """Return guilds, or a test override if set."""
        if self._guilds_override is not None:
            return self._guilds_override
        return super().guilds

    @guilds.setter
    def guilds(self, value):
        self._guilds_override = value

    @property
    def _voice_is_active(self) -> bool:
        """True when the voice adapter is connected and TTS should pace text."""
        return self.voice_adapter is not None and self.voice_adapter.is_connected

    def init_voice(
        self, mixer_settings: object | None = None
    ) -> None:
        """Instantiate the DiscordVoiceAdapter for this bot.

        Optionally accepts MixerSettings to configure ducking parameters.
        """
        from sidequest.discord.voice_adapter import DiscordVoiceAdapter

        kwargs: dict = {}
        if mixer_settings is not None:
            duck_db = getattr(mixer_settings, "duck_amount_db", -12.0)
            kwargs["duck_level"] = 10 ** (duck_db / 20)

        self.voice_adapter = DiscordVoiceAdapter(**kwargs)

    def wire_voice_to_orchestrator(self) -> None:
        """Wire the voice adapter into the orchestrator for TTS streaming."""
        if self.orchestrator is None or self.voice_adapter is None:
            return
        self.orchestrator.voice_adapter = self.voice_adapter

    # -- Voice channel lifecycle -----------------------------------------------

    async def join_voice_channel(
        self, voice_channel: discord.VoiceChannel | discord.StageChannel,
    ) -> bool:
        """Join a Discord voice/stage channel via the voice adapter.

        For stage channels, also creates a stage instance and becomes a speaker.
        Returns True on success, False on failure.
        """
        if self.voice_adapter is None:
            return True

        try:
            await self.voice_adapter.warm_up()
            await self.voice_adapter.connect(voice_channel)
        except Exception:
            logger.exception("Failed to join voice channel")
            return False

        # Stage channel: ensure stage instance exists and become a speaker
        if isinstance(voice_channel, discord.StageChannel):
            try:
                # Create stage instance (goes "live") only if none exists
                if voice_channel.instance is None:
                    await voice_channel.create_instance(
                        topic="Sidequest — AI Dungeon Master",
                    )
                    logger.info("Created stage instance for %s", voice_channel.name)
                else:
                    logger.info("Stage instance already active for %s", voice_channel.name)

                # Wait for voice state to propagate before requesting speaker
                guild = voice_channel.guild
                for attempt in range(5):
                    if guild.me.voice is not None:
                        break
                    logger.debug("Waiting for voice state... (attempt %d)", attempt + 1)
                    await asyncio.sleep(1)

                await guild.me.edit(suppress=False)
                logger.info("Bot is now a speaker in stage channel %s", voice_channel.name)
            except discord.NotFound:
                # Voice state not registered yet — retry once after delay
                logger.warning("Voice state not found, retrying speaker promotion...")
                await asyncio.sleep(3)
                try:
                    await guild.me.edit(suppress=False)
                    logger.info("Speaker promotion succeeded on retry")
                except Exception:
                    logger.exception("Speaker promotion retry failed (audio may not work)")
            except Exception:
                logger.exception("Stage channel speaker setup failed (audio may not work)")

        return True

    async def leave_voice_channel(self) -> None:
        """Leave the current voice channel."""
        if self.voice_adapter is None:
            return
        await self.voice_adapter.disconnect()

    async def shutdown_voice(self) -> None:
        """Shut down the voice adapter and release resources."""
        if self.voice_adapter is None:
            return
        await self.voice_adapter.shutdown()

    async def end_session(self) -> None:
        """End the game session, cleaning up voice resources."""
        # Shut down voice input pipeline first
        if self.voice_pipeline is not None:
            try:
                await self.voice_pipeline.shutdown()
                self.voice_pipeline = None
            except Exception:
                logger.exception("Voice input pipeline shutdown failed")

        try:
            await self.shutdown_voice()
        except Exception:
            logger.exception("Voice shutdown failed during end_session")

    def find_voice_channel(self) -> discord.VoiceChannel | discord.StageChannel | None:
        """Find the best voice/stage channel for audio.

        Priority:
        1. Stage channel matching game channel name (DAVE-exempt)
        2. Stage channel named 'sidequest-stage' or similar
        3. Any stage channel (preferred over voice — no DAVE encryption)
        4. Voice channel matching game channel name
        5. First voice channel
        """
        for guild in self.guilds:
            # 1. Stage channel matching game channel name
            for sc in guild.stage_channels:
                if sc.name.lower() == self.game_channel_name.lower():
                    return sc

            # 2. Stage channel with 'sidequest' in the name
            for sc in guild.stage_channels:
                if "sidequest" in sc.name.lower():
                    return sc

            # 3. Any stage channel
            if guild.stage_channels:
                return guild.stage_channels[0]

            # 4. Voice channel matching game channel name
            for vc in guild.voice_channels:
                if vc.name.lower() == self.game_channel_name.lower():
                    return vc

            # 5. Fall back to first voice channel
            if guild.voice_channels:
                return guild.voice_channels[0]
        return None

    async def change_presence(self, **kwargs):
        """Set the bot's presence, silently skipping if not yet connected."""
        if self.ws is not None:
            await super().change_presence(**kwargs)

    async def on_ready(self):
        """Handle bot ready event."""
        # Ensure Opus is loaded for voice support (macOS ARM64 can't auto-discover it)
        if not discord.opus.is_loaded():
            import ctypes.util

            opus_path = ctypes.util.find_library("opus")
            if opus_path:
                try:
                    discord.opus.load_opus(opus_path)
                    logger.info("Opus loaded from %s", opus_path)
                except Exception as exc:
                    logger.warning("Failed to load Opus: %s — voice will not work", exc)
            else:
                logger.warning("Opus library not found — voice will not work")

        logger.info("Logged in as %s", self.user.name)
        activity = discord.Activity(
            type=discord.ActivityType.playing, name="Sidequest"
        )
        await self.change_presence(activity=activity)

        # Sync slash commands with Discord
        try:
            synced = await self.tree.sync()
            logger.info("Synced %d slash commands", len(synced))
        except Exception as exc:
            logger.warning("Failed to sync slash commands: %s", exc)

        # Find the game channel by name
        if self.game_channel_name:
            for guild in self.guilds:
                for channel in guild.text_channels:
                    if channel.name == self.game_channel_name:
                        self.game_channel = channel
                        logger.info("Bound to game channel #%s", channel.name)
                        break
                if self.game_channel:
                    break
            if self.game_channel is None:
                logger.warning(
                    "Game channel '%s' not found in any guild",
                    self.game_channel_name,
                )
            elif self.orchestrator:
                # Auto-initialize voice adapter if not already set
                if self.voice_adapter is None:
                    try:
                        self.init_voice()
                    except Exception:
                        logger.exception("Voice init failed — continuing without voice")
                self.wire_voice_to_orchestrator()

                # Auto-join voice channel for audio pipeline
                voice_channel = self.find_voice_channel()
                if voice_channel is not None:
                    joined = await self.join_voice_channel(voice_channel)
                    if joined:
                        logger.info("Joined voice channel: %s", voice_channel.name)
                        # Disable local pygame mixer — audio goes through Discord voice only
                        if self.orchestrator and self.orchestrator.audio_queue:
                            self.orchestrator.audio_queue._mixer = None

                        # Start voice INPUT pipeline — reuse the voice adapter's
                        # connection. Pycord's VoiceClient supports both play()
                        # and start_recording() on the same connection.
                        try:
                            from sidequest.discord.voice_pipeline import VoicePipeline
                            self.voice_pipeline = VoicePipeline(
                                session=self.multiplayer_session,
                                orchestrator=self.orchestrator,
                                bot_user_id=self.user.id if self.user else None,
                            )
                            vc = self.voice_adapter._voice_client if self.voice_adapter else None
                            if vc is not None:
                                await self.voice_pipeline.start(vc)
                                logger.info("Voice input pipeline started")
                            else:
                                logger.warning("No voice client for voice input")
                        except Exception:
                            logger.exception("Voice input pipeline failed — text input still works")
                    else:
                        logger.warning("Failed to join voice channel: %s", voice_channel.name)
                else:
                    logger.info("No voice channel found — audio will be text-only")
                    # Warm up voice adapter anyway so TTS pipeline is ready
                    # if a voice channel is joined later
                    if self.voice_adapter is not None:
                        try:
                            await self.voice_adapter.warm_up()
                        except Exception:
                            logger.exception("Voice adapter warm-up failed")

                # Session recovery: reload auto-save if available
                if self.orchestrator.save_dir:
                    try:
                        result = await recover_session(self.orchestrator.save_dir)
                        if result.success and result.state:
                            self.orchestrator.state = result.state
                            logger.info("Session recovered from auto-save")
                    except Exception:
                        logger.exception("Session recovery failed — starting fresh")

                try:
                    await self.orchestrator.start()
                except Exception:
                    logger.exception("Failed to start orchestrator")
                    await self.game_channel.send(
                        "Failed to initialize the game session. Check logs and restart."
                    )
                    return

                # Channel mirror: post shared narration to a separate spectator channel
                # Only enable when a distinct spectator channel is configured;
                # using the game channel itself causes duplicate messages.
                self.channel_mirror = ChannelMirror(channel=None)

                # Full welcome on first connect, log-only notice on restarts
                recent = [
                    m
                    async for m in self.game_channel.history(limit=5)
                    if m.author.id == self.user.id
                ]
                if recent:
                    logger.info("Reconnected to #%s (suppressing player-visible message)", self.game_channel.name)
                else:
                    genre_name = ""
                    if self.orchestrator and hasattr(self.orchestrator, "genre_pack"):
                        genre_name = getattr(
                            self.orchestrator.genre_pack, "name", ""
                        )
                    welcome = discord.Embed(
                        title="Sidequest",
                        description=(
                            "An AI Dungeon Master — so everyone gets to play.\n\n"
                            "Type a message to begin your adventure."
                        ),
                        color=0x9B59B6,
                    )
                    if genre_name:
                        welcome.set_footer(text=f"Genre: {genre_name}")
                    await self.game_channel.send(embed=welcome)

    async def post_join_message(self, channel):
        """Post a join message to the channel and add reaction emojis."""
        msg = await channel.send("React with ⚔️ to join the quest!")
        await msg.add_reaction("⚔️")
        self.join_message_id = msg.id
        return msg

    async def on_raw_reaction_add(self, payload):
        """Track players who react to the join message."""
        if payload.message_id != self.join_message_id:
            return
        if payload.member and payload.member.bot:
            return
        self.players.add(payload.user_id)

    async def on_raw_reaction_remove(self, payload):
        """Untrack players who remove their reaction."""
        if payload.message_id != self.join_message_id:
            return
        self.players.discard(payload.user_id)

    def get_player_ids(self) -> set[int]:
        """Return the set of tracked player user IDs."""
        return set(self.players)

    @property
    def player_count(self) -> int:
        """Return the number of tracked players."""
        return len(self.players)

    def setup_multiplayer_session(
        self,
        orchestrator: Orchestrator,
        players: dict[str, Character],
        party_channel=None,
        turn_timeout: int | float = 60,
    ) -> None:
        """Wire a MultiplayerSession to this bot for DM turn collection."""
        self.multiplayer_session = MultiplayerSession(
            orchestrator=orchestrator,
            players=players,
        )
        self.party_channel = party_channel
        self.turn_timeout = turn_timeout

    async def on_message(self, message):
        """Handle incoming messages, routing /turn commands from DMs."""
        # Ignore bot's own messages
        if self._user_override is not None:
            if message.author.id == self._user_override.id:
                return
        elif self._connection.user is not None:
            if message.author.id == self._connection.user.id:
                return

        # Channel-based single-player mode
        if (
            self.game_channel is not None
            and message.channel.id == self.game_channel.id
            and self.orchestrator is not None
        ):
            self.players.add(message.author.id)
            author_id = message.author.id

            # Mid-creation: route channel responses to active flow
            if author_id in self._creation_flows:
                flow = self._creation_flows[author_id]
                await flow.handle_response(message.content)
                if flow.builder.state == BuilderState.COMPLETE:
                    del self._creation_flows[author_id]
                    await message.channel.send(
                        f"{message.author.mention} Character created! Type something to begin your adventure."
                    )
                return

            # First-time player: start character creation in DMs
            # Skip for bot users — they can't receive DMs
            if (
                not message.author.bot
                and hasattr(self.orchestrator, "genre_pack")
                and hasattr(self.orchestrator, "state")
                and author_id not in self._creation_flows
                and author_id not in self._creation_failed
            ):
                state = self.orchestrator.state
                player_name = message.author.display_name
                has_character = any(
                    c.player_name == player_name for c in state.characters
                )
                if not has_character:
                    try:
                        dm_channel = await message.author.create_dm()
                        user_proxy = _ChannelUser(dm_channel, message.author)
                        dm = CharacterCreationDM(
                            user=user_proxy,
                            genre_pack=self.orchestrator.genre_pack,
                            state=state,
                        )
                        self._creation_flows[author_id] = dm
                        await dm.start()
                        await message.channel.send(
                            f"{message.author.mention} Check your DMs to create your character!"
                        )
                    except Exception:
                        logger.exception("Failed to start character creation for %s", message.author)
                        self._creation_failed.add(author_id)
                        self._creation_flows.pop(author_id, None)
                        await message.channel.send(
                            "Couldn't start character creation — make sure your DMs are open! Try `!join` to retry."
                        )
                    return

            async with message.channel.typing():
                try:
                    response = await self.orchestrator.handle_player_input(
                        message.content
                    )
                    text = str(response).strip()

                    if _is_combat_response(text):
                        # Combat: narrative as plain text, mechanics in embed
                        clean_text = _strip_mechanics(text)
                        fields, turn_footer = _extract_combat_fields(text)
                        # Narration as plain text — voice-synced if TTS active
                        if self._voice_is_active:
                            await _send_voice_synced(message.channel, clean_text)
                        else:
                            chunks = _split_at_paragraphs(clean_text, _CONTENT_LIMIT)
                            for chunk in chunks:
                                await message.channel.send(content=chunk)
                        # Combat stats as compact embed
                        if fields:
                            embed = discord.Embed(color=0xE74C3C)
                            for name, value in fields:
                                embed.add_field(name=name, value=value, inline=True)
                            if turn_footer:
                                embed.set_footer(text=turn_footer)
                            await message.channel.send(embed=embed)
                    else:
                        # Normal narration — voice-synced if TTS active
                        if self._voice_is_active:
                            await _send_voice_synced(message.channel, text)
                        else:
                            chunks = _split_at_paragraphs(text, _CONTENT_LIMIT)
                            for chunk in chunks:
                                await message.channel.send(content=chunk)
                except Exception as exc:
                    logger.exception("Failed to handle channel message")
                    exc_msg = str(exc).lower()
                    if any(
                        word in exc_msg
                        for word in ("timeout", "rate", "overloaded", "503")
                    ):
                        await message.channel.send(
                            "The Narrator council is momentarily overwhelmed. "
                            "Try again in a moment."
                        )
                    else:
                        await message.channel.send(
                            "The Narrator council couldn't interpret that. "
                            "Try rephrasing your action."
                        )
            return

        # Only handle DM messages
        if not isinstance(message.channel, discord.DMChannel):
            return

        author_id = message.author.id

        # Character creation routing: mid-flow responses
        if author_id in self._creation_flows:
            await self._creation_flows[author_id].handle_response(message.content)
            if self._creation_flows[author_id].builder.state == BuilderState.COMPLETE:
                del self._creation_flows[author_id]
            return

        # Character creation routing: player has no character → start creation
        if (
            self.orchestrator is not None
            and hasattr(self.orchestrator, "genre_pack")
            and hasattr(self.orchestrator, "state")
        ):
            state = self.orchestrator.state
            player_name = message.author.display_name
            has_character = any(
                c.player_name == player_name for c in state.characters
            )
            if not has_character:
                user_proxy = _ChannelUser(message.channel, message.author)
                dm = CharacterCreationDM(
                    user=user_proxy,
                    genre_pack=self.orchestrator.genre_pack,
                    state=state,
                )
                self._creation_flows[author_id] = dm
                try:
                    await dm.start()
                except Exception:
                    logger.exception("Failed to start DM creation for %s", message.author)
                    self._creation_flows.pop(author_id, None)
                return

        content = message.content
        if not content.lower().startswith("/turn"):
            return

        # No active session
        if self.multiplayer_session is None:
            await message.channel.send(
                "No session is active. Use /start to begin a game."
            )
            return

        # Extract action text after /turn prefix
        action_text = content[5:].strip()
        if not action_text:
            await message.channel.send(
                "Please provide an action. Example: /turn I attack the goblin"
            )
            return

        player_id = str(message.author.id)

        # Check if player is in the session
        if player_id not in self.multiplayer_session.players:
            await message.channel.send(
                "You are not a player in the current session. "
                "You are not part of this game."
            )
            return

        # Submit the action
        try:
            result = await self.multiplayer_session.submit_action(
                player_id, action_text
            )
        except InvalidTurnAction as e:
            error_msg = str(e)
            if "already submitted" in error_msg.lower():
                await message.channel.send(
                    "You have already submitted an action this turn."
                )
            else:
                await message.channel.send(f"Error: {error_msg}")
            return

        if result.status == TurnStatus.WAITING:
            pending = self.multiplayer_session.pending_players
            await message.channel.send(
                f"Action received. Waiting for {len(pending)} other player(s)..."
            )
        elif result.status == TurnStatus.RESOLVED:
            # Show typing indicator while delivering narration
            if self.party_channel is not None:
                await self.party_channel.trigger_typing()
            await self._deliver_narration(result)

    async def _deliver_narration(self, result) -> None:
        """Deliver narration to all player DMs and the party channel."""
        turn_number = self.multiplayer_session.turn_number - 1  # Already incremented

        # Deliver to each player's DM
        for player_id, narration_text in list(result.narration.items()):
            try:
                user = self.get_user(int(player_id))
                if user is None:
                    logger.warning(
                        "Failed to deliver DM to player %s: user not found",
                        player_id,
                    )
                    continue
                dm_channel = await user.create_dm()
                await dm_channel.send(f"**Turn {turn_number}**\n\n{narration_text}")
            except Exception:
                logger.warning(
                    "Failed to deliver DM narration to player %s",
                    player_id,
                    exc_info=True,
                )

        # Deliver to party channel
        if self.party_channel is not None:
            try:
                # Get narration text (all players get the same pre-E11)
                narration_text = next(iter(result.narration.values()), "")
                # Plain text narration with turn header
                formatted = f"**Turn {turn_number}**\n\n{narration_text}"
                for chunk in _split_at_paragraphs(formatted, _CONTENT_LIMIT):
                    await self.party_channel.send(content=chunk)
            except Exception:
                logger.warning(
                    "Failed to deliver narration to party channel",
                    exc_info=True,
                )

    async def check_turn_timeout(self) -> None:
        """Check if the turn has timed out and resolve with available actions."""
        if self.multiplayer_session is None:
            return

        # If no actions pending (turn already resolved or no turn in progress),
        # do nothing
        pending = self.multiplayer_session.pending_players
        if not pending:
            return

        # If there are no submitted actions at all, nothing to resolve
        if not self.multiplayer_session.turn_manager.actions:
            return

        # Notify timed-out players
        for player_id in list(pending):
            try:
                user = self.get_user(int(player_id))
                if user is not None:
                    dm_channel = await user.create_dm()
                    await dm_channel.send(
                        "Your turn timed out. A default action was used."
                    )
            except Exception:
                logger.warning(
                    "Failed to notify timed-out player %s",
                    player_id,
                    exc_info=True,
                )

        # Submit default actions for missing players to trigger barrier
        for player_id in list(pending):
            try:
                result = await self.multiplayer_session.submit_action(
                    player_id, DEFAULT_TIMEOUT_ACTION
                )
                if result.status == TurnStatus.RESOLVED:
                    await self._deliver_narration(result)
            except Exception:
                logger.warning(
                    "Failed to submit timeout action for player %s",
                    player_id,
                    exc_info=True,
                )


def main():
    """Entry point for sidequest-discord console script."""
