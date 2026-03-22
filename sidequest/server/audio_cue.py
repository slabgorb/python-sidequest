"""Build AUDIO_CUE wire payload from AudioInterpreter output."""

from __future__ import annotations

from sidequest.audio.models import AudioCue, AudioLane


def build_audio_cue_payload(cues: list[AudioCue]) -> dict:
    """Convert a list of AudioCue objects to the AUDIO_CUE wire payload.

    Returns:
        {"mood": str | None, "sfx_triggers": list[str], "music_track": str | None}
    """
    mood: str | None = None
    music_track: str | None = None
    sfx_triggers: list[str] = []

    for cue in cues:
        if cue.lane == AudioLane.MUSIC and cue.mood is not None:
            mood = cue.mood.value
        elif cue.lane == AudioLane.SFX and cue.sfx_id is not None:
            sfx_triggers.append(cue.sfx_id)

    return {
        "mood": mood,
        "sfx_triggers": sfx_triggers,
        "music_track": music_track,
    }
