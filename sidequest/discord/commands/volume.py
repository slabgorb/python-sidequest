"""Discord /volume command — per-channel volume with guild persistence.

Story 20-7: /volume <channel> <level> sets volume, /volume shows current levels.
"""

from __future__ import annotations

VALID_CHANNELS = ("music", "sfx", "voice")


async def volume_command(
    interaction,
    *,
    mixer=None,
    channel: str | None = None,
    level: int | None = None,
    session_state: dict | None = None,
) -> None:
    """Set or display volume levels.

    /volume             — show current levels for all channels
    /volume music 50    — set music to 50%
    """
    if channel is None and level is None:
        # Display current levels
        lines = []
        for ch in VALID_CHANNELS:
            vol = mixer.get_volume(ch)
            pct = int(vol * 100)
            lines.append(f"{ch}: {pct}%")
        msg = "Current volume levels:\n" + "\n".join(lines)
        await interaction.response.send_message(msg)
        return

    # Channel validation
    if channel not in VALID_CHANNELS:
        await interaction.response.send_message(
            f"Invalid channel '{channel}'. Valid channels: music, sfx, voice"
        )
        return

    # Range validation
    if level is None or level < 0 or level > 100:
        await interaction.response.send_message(
            "Volume must be between 0 and 100."
        )
        return

    # Set volume (convert 0-100 to 0.0-1.0)
    normalized = level / 100.0
    mixer.set_volume(channel, normalized)

    # Persist per guild
    if session_state is not None and interaction.guild_id is not None:
        guild_key = str(interaction.guild_id)
        if guild_key not in session_state:
            session_state[guild_key] = {}
        session_state[guild_key][channel] = normalized

    await interaction.response.send_message(
        f"Volume {channel} set to {level}%"
    )


def restore_guild_volumes(
    mixer,
    *,
    guild_id: int,
    session_state: dict,
) -> None:
    """Restore saved volume settings for a guild on session start."""
    guild_key = str(guild_id)
    saved = session_state.get(guild_key, {})
    for channel, volume in saved.items():
        if channel in VALID_CHANNELS:
            mixer.set_volume(channel, volume)
