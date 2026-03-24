# Audio Pipeline

How narration text becomes sound on the player's machine. The pipeline starts when a player submits an action and ends when the AudioMixer crossfades to the new track or fires a sound effect.

Two parallel paths diverge after the server assembles the full narration response: the **narration stream** (chunks sent during generation) and the **audio analysis** (runs after the full response is assembled). The audio path never blocks narration delivery.

## Sequence Diagram

```mermaid
sequenceDiagram
    participant Player
    participant Client
    participant WS as WebSocket
    participant Server
    participant Orchestrator
    participant AI as AudioInterpreter
    participant LB as LibraryBackend
    participant LAC as LocalAudioClient
    participant Mixer as AudioMixer

    Note over Player, Mixer: Player Action → Narration Streaming

    Player->>Client: Types action in input bar
    Client->>WS: PLAYER_ACTION {action}
    WS->>Server: _handle_action(player_id, action, ws)
    Server->>Orchestrator: handle_player_input_streaming(action)

    loop For each generated chunk
        Orchestrator-->>Server: yield chunk
        Server-->>WS: NARRATION_CHUNK {text, seq}
        WS-->>Client: Append to narrative view
    end

    Server->>WS: NARRATION_END
    Server->>Server: response = join(all chunks)

    Note over Server, Mixer: Audio Analysis (non-blocking, failure-safe)

    Server->>Server: _broadcast_audio_cue(response)
    Server->>Server: audio_config = genre_pack.audio

    rect rgb(40, 40, 60)
        Note right of Server: Text Analysis
        Server->>AI: interpret(narration, audio_config)
        AI->>AI: Lowercase text, scan _MOOD_KEYWORDS (enum-keyed)
        AI->>AI: Scan genre mood_keywords (string-keyed)
        AI->>AI: Pick highest-scoring mood (min threshold: 1 hit)
        AI->>AI: Boost intensity for dramatic words
        AI->>AI: Scan _SFX_KEYWORDS for sound effects
        AI-->>Server: list[AudioCue] (1 music + N sfx)
    end

    rect rgb(40, 60, 40)
        Note right of Server: Track Resolution
        Server->>LB: build_audio_cue_payload(cues, backend)
        loop For each cue
            LB->>LB: resolve(cue)
            alt Music cue
                LB->>LB: Check ThemeFamily variations first
                LB->>LB: Fall back to mood_tracks dict
                LB->>LB: _rotator.pick(tracks, intensity)
                LB->>LB: Verify file exists at base_path / track
            else SFX cue
                LB->>LB: Look up sfx_library[sfx_id]
                LB->>LB: Random choice from variants
            end
        end
        LB-->>Server: {mood, music_track (relative), sfx_triggers}
    end

    Server->>WS: AUDIO_CUE {mood, music_track, sfx_triggers}

    Note over Client, Mixer: Client-Side Playback

    WS->>Client: _on_audio_cue(payload)
    Client->>LAC: handle_audio_cue(payload)

    alt Mood changed (mood != current_mood)
        LAC->>LAC: _resolve_audio_path(music_track)
        alt Path A — Local filesystem
            LAC->>LAC: Check _audio_dir / track (pack_dir from SESSION_EVENT)
        else Path B — HTTP fetch
            LAC->>Server: GET /genre/{track} (static route)
            Server-->>LAC: Audio file bytes → temp file
        end
        LAC->>Mixer: crossfade(channel="music", path, duration_ms=3000)
        alt Nothing playing
            Mixer->>Mixer: Hard-cut play via pygame.mixer.Sound
        else Track already playing
            Mixer->>Mixer: Move old track to fade channel
            Mixer->>Mixer: Start new track at volume 0
            Mixer->>Mixer: Crossfade over 3000ms
        end
        LAC->>LAC: _current_mood = mood
    else Mood unchanged
        Note over LAC: Skip — suppress repeated triggers
    end

    loop For each SFX trigger
        LAC->>LAC: _resolve_audio_path(sfx_id)
        LAC->>Mixer: play(channel="sfx", path)
    end
```

## Key Design Decisions

**Audio never blocks narration.** The `_broadcast_audio_cue()` call is wrapped in a try/except after narration delivery completes. If audio analysis fails, the player still sees their story.

**Mood deduplication on the client.** The client tracks `_current_mood` and only triggers a crossfade when the mood actually changes. Repeated narration in the same mood produces no audio churn.

**Two resolution paths.** Local clients that have the genre pack on disk (set via `pack_dir` in the `SESSION_EVENT` at connect time) skip HTTP entirely. Remote clients fetch tracks from the server's static `/genre` route, which serves the genre pack directory.

**Keyword-based, not LLM-based.** The AudioInterpreter uses regex word-boundary matching against a keyword dictionary, not an LLM call. This keeps audio cue detection fast and deterministic.

## Source Files

| File | Role |
|------|------|
| `sidequest/server/app.py` | Action handling, narration streaming, audio cue broadcast, static file serving |
| `sidequest/audio/interpreter.py` | `AudioInterpreter.interpret()` — text to AudioCue list |
| `sidequest/audio/library_backend.py` | `LibraryBackend.resolve()` — mood/sfx to file path |
| `sidequest/server/audio_cue.py` | `build_audio_cue_payload()` — wire format construction |
| `sidequest/client/app.py` | `_on_audio_cue()` — client dispatch |
| `sidequest/client/local_audio.py` | `LocalAudioClient` — path resolution and mixer calls |
| `sidequest/audio/mixer.py` | `AudioMixer` — pygame crossfade and playback |
