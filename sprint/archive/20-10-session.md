# Story 20-10: Music cue significance filtering — silence as first-class output

**Story:** 20-10
**Epic:** 20 — Thematic Audio Variations
**Points:** 5
**Workflow:** tdd
**Phase:** red
**Repos:** sidequest
**Branch:** feat/20-10-music-cue-significance-filtering
**Started:** 2026-03-19

## Context

Music should not play on every turn. Currently the narrator's emotional narrative triggers MusicDirector on every turn, creating constant background music that undermines dramatic moments. We need to implement significance filtering so music only plays during dramatic beats. **Silence is part of the soundtrack** — just as important as the music itself, and follows the principle from SOUL.md: "Cost Scales with Drama."

### Problem
- MusicDirector interprets narrative on every turn regardless of importance
- No mechanism to suppress music during mundane turns
- Silence loses narrative weight because it's never intentional — always ambient
- AudioInterpreter keyword matching requires only 1 keyword (too low threshold)
- No cooldown prevents re-triggering the same mood within short timeframes
- Music feels like a jukebox, not like a film composer making deliberate choices

### Solution

Four complementary changes:

1. **MusicDirector response schema**: Add `play: bool` field to the JSON response schema. Instruct Claude to return `play: false` when the narrative is mundane (routine exploration, skill checks, casual NPC banter). Only return `play: true` when narrative has dramatic weight (combat starts, major revelation, emotional beats, danger, discovery).

2. **AudioInterpreter minimum threshold**: Raise minimum keyword score from 1 to 2 in AudioInterpreter. This reduces false-positive mood detection when keywords appear coincidentally.

3. **FADE_OUT cue type**: Add `FADE_OUT` to AudioCue for drama-drop transitions. When music fades out, AudioMixer handles the fade duration and stops playback without abrupt cuts.

4. **Same-mood cooldown**: Add per-mood cooldown tracking to MusicDirector. When music cue is issued for a mood, suppress re-triggers of the same mood for N turns (default 3-5 turns, configurable). Reset on mood change. Prevents the "same mood every turn" jukebox effect.

### Key Files
- `sidequest/agents/music_director.py` — MusicDirector.interpret(), _parse_response(), _call_claude()
- `sidequest/audio/models.py` — AudioCue model (add `play` field and `FADE_OUT` cue type)
- `sidequest/audio/interpreter.py` — AudioInterpreter keyword matching threshold
- `sidequest/audio/mixer.py` — AudioMixer fade-out handling (if needed)
- Tests: `tests/test_music_director*.py`, `tests/test_audio_interpreter.py`

### Acceptance Criteria

1. **MusicDirector response schema**:
   - JSON response includes `play: bool` field (default true for backward compatibility)
   - System prompt instructs Claude to return `play: false` for mundane narrative
   - Tests verify play:false suppresses cue emission
   - Tests verify play:true passes cue through

2. **AudioInterpreter threshold**:
   - Minimum keyword score raised from 1 to 2
   - Single keyword hit no longer triggers mood detection
   - Two or more keyword hits (or high-match single) still trigger
   - Backward compatible with existing mood tracks

3. **FADE_OUT cue type**:
   - AudioCue lane supports MUSIC lane with play: false
   - Optional `fade_out_ms` parameter for fade duration (default 1500ms)
   - Tests verify FADE_OUT cue emitted when play: false and music is playing
   - AudioMixer respects fade_out_ms and stops playback after fade

4. **Same-mood cooldown**:
   - MusicDirector tracks mood_cooldown_turns (configurable, default 3)
   - Mood cue suppressed if same mood was played within cooldown window
   - Cooldown resets on mood change
   - Tests verify same-mood re-trigger suppressed
   - Tests verify different mood always plays
   - Tests verify cooldown reset on mood change

5. **Integration**:
   - Full TDD test suite covering all four changes
   - No music plays on mundane narrative turns (verified in narrative test)
   - Drama-drop transitions fade out music smoothly
   - High-intensity moments trigger music reliably
   - Less music overall (more silence) but each cue feels intentional

### References
- Epic 20 PRD: `sprint/epic-20.yaml`
- SOUL.md: "Cost Scales with Drama" principle
- Audio architecture: `docs/architecture.md` (agents/music section)
- Audio models: `sidequest/audio/models.py`

## Story Details

**Type:** Feature
**Priority:** P1
**Depends On:** None (20-9 crossfade landed; 20-8 claude -p migration landed)

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T22:15:46Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| red | 2026-03-19 | - | - |

## Sm Assessment

Story 20-10 is the capstone of epic 20 — making music intelligent rather than constant. Four-part solution: MusicDirector play/no-play schema, AudioInterpreter threshold, FADE_OUT cue type, and per-mood cooldown. Aligns with SOUL.md's "Cost Scales with Drama" principle. 5-point estimate appropriate given breadth across MusicDirector, AudioInterpreter, AudioCue, and AudioMixer. Ready for RED.

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No design deviations