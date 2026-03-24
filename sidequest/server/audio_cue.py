"""Build AUDIO_CUE wire payload from AudioInterpreter output."""

from __future__ import annotations

from pathlib import Path

from sidequest.audio.models import AudioCue, AudioLane
from sidequest.audio.protocol import AudioBackend


def build_audio_cue_payload(
    cues: list[AudioCue],
    *,
    audio_backend: AudioBackend | None = None,
) -> dict:
    """Convert a list of AudioCue objects to the AUDIO_CUE wire payload.

    Args:
        cues: AudioCue list from AudioInterpreter.
        audio_backend: Optional backend to resolve cues to file paths.

    Returns:
        {"mood": str | None, "sfx_triggers": list[str], "music_track": str | None}
    """
    mood: str | None = None
    music_track: str | None = None
    sfx_triggers: list[str] = []

    for cue in cues:
        if cue.lane == AudioLane.MUSIC and cue.mood is not None:
            mood = cue.mood.value if hasattr(cue.mood, "value") else cue.mood
            if audio_backend is not None:
                resolved = audio_backend.resolve(cue)
                if resolved is not None:
                    base = getattr(audio_backend, "base_path", None)
                    if base is not None:
                        try:
                            music_track = str(resolved.relative_to(base))
                        except ValueError:
                            music_track = str(resolved)
                    else:
                        music_track = str(resolved)
        elif cue.lane == AudioLane.SFX and cue.sfx_id is not None:
            sfx_triggers.append(cue.sfx_id)
            if audio_backend is not None:
                resolved = audio_backend.resolve(cue)
                if resolved is not None:
                    base = getattr(audio_backend, "base_path", None)
                    if base is not None:
                        try:
                            rel = str(resolved.relative_to(base))
                        except ValueError:
                            rel = str(resolved)
                    else:
                        rel = str(resolved)
                    # Replace the sfx_id with the resolved path
                    sfx_triggers[-1] = rel

    return {
        "mood": mood,
        "sfx_triggers": sfx_triggers,
        "music_track": music_track,
    }
