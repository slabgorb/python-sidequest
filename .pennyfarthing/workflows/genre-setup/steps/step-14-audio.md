# Step 14: Audio Moods & SFX

<purpose>
Define mood track categories for AI music generation (ACE-Step), SFX categories, creature voice presets, and mixer settings. Audio is generated later — this step defines the prompts and structure.
</purpose>

<instructions>
1. Review genre vision and combat design from prior steps
2. Define mood track categories (exploration, combat, tension, rest, plus genre-specific)
3. Write AI generation prompts for each mood
4. Define SFX categories relevant to the genre
5. Define creature voice presets if applicable
6. Configure mixer settings
7. Write audio.yaml to `genre_packs/{slug}/audio.yaml`
</instructions>

<output>
- 5-8 mood track categories defined with generation prompts
- SFX categories defined
- Creature voice presets defined (if applicable)
- Mixer settings configured
- `genre_packs/{slug}/audio.yaml` written
</output>

## How Audio Works

Sidequest uses ACE-Step for AI music generation. Each mood track gets:
- A **category name** (exploration, combat, etc.)
- A **generation prompt** for the AI music model
- **BPM range** for tempo guidance
- Multiple **variations** generated per mood

SFX are triggered by game events (door opening, combat, etc.).

Creature voice presets modify TTS output for non-human NPCs.

## Reference: low_fantasy audio.yaml

```yaml
mood_tracks:
  exploration:
    - path: audio/music/exploration.ogg
      title: "Wanderer's Path"
      bpm: 90
  combat:
    - path: audio/music/combat.ogg
      title: "Steel and Mud"
      bpm: 140
  tension:
    - path: audio/music/tension.ogg
      title: "Shadows Gather"
      bpm: 70
  tavern:
    - path: audio/music/tavern.ogg
      title: "The Merry Minstrel"
      bpm: 120
  mystery:
    - path: audio/music/mystery.ogg
      title: "Unseen Threads"
      bpm: 75
  sorrow:
    - path: audio/music/sorrow.ogg
      title: "Ashes and Embers"
      bpm: 55
  rest:
    - path: audio/music/rest.ogg
      title: "Campfire Lullaby"
      bpm: 65

sfx_library:
  sword_clash:
    - audio/sfx/sword_clash.ogg
  door_creak:
    - audio/sfx/door_creak.ogg
  footsteps:
    - audio/sfx/footsteps.ogg

creature_voice_presets:
  dragon:
    creature_type: dragon
    description: "Deep, rumbling voice with cavernous reverb"
    pitch: 0.6
    rate: 0.8
    effects:
      - type: reverb
        params:
          room_size: 0.8

mixer:
  music_volume: 0.4
  sfx_volume: 0.7
  voice_volume: 1.0
  duck_music_for_voice: true
  duck_amount_db: -12.0
  crossfade_default_ms: 3000

ai_generation:
  enabled: true
  model: musicgen_small
  max_generation_time_s: 15
  cache_generated: true
```

## Elicitation Questions

### 1. Mood Categories

> Every genre needs these base moods:
> - **exploration** — traveling, discovering, wandering
> - **combat** — fighting, action, danger
> - **tension** — suspense, unease, something wrong
> - **rest** — camp, safe space, recovery
>
> What genre-specific moods should be added? (2-4 additional)
>
> Examples by genre:
> - low_fantasy: tavern, mystery, sorrow
> - elemental_harmony: spirit, teahouse, triumph
> - mutant_wasteland: ruins, settlement, mystery
>
> What moods are unique to YOUR genre?

### 2. Music Style per Mood

> For each mood, describe the musical style in terms a human musician would understand:
> - **Instruments** — what instruments define this mood?
> - **Tempo** — BPM range (slow: 50-70, moderate: 80-110, fast: 120-160)
> - **Feel** — what emotional quality? (haunting, driving, peaceful, chaotic)
> - **Reference tracks** — any real songs or soundtracks that capture this?

### 3. SFX Categories

> What sounds punctuate gameplay in this genre? Group them:
>
> - **Combat sounds** — weapon impacts, shields, explosions
> - **Environment sounds** — doors, weather, ambient
> - **Movement sounds** — footsteps, climbing, vehicles
> - **Item sounds** — inventory, currency, containers
> - **Magic/tech sounds** — channeling, activation, effects
> - **Social sounds** — crowd, speech, reactions
>
> List the specific SFX categories your genre needs.

### 4. Creature Voice Presets

> Does this genre have non-human NPCs that need voice modification?
>
> For each creature type:
> - **creature_type** — identifier
> - **description** — what the voice sounds like
> - **pitch** — multiplier (0.5 = deep, 1.0 = normal, 1.5 = high)
> - **rate** — speed multiplier (0.5 = slow, 1.0 = normal, 1.5 = fast)
> - **effects** — reverb, filters (lowpass, highpass)

### 5. Mixer Settings

> Standard mixer settings work for most genres. Adjust if needed:
> - **music_volume** — background music level (0.3-0.5)
> - **sfx_volume** — sound effect level (0.6-0.8)
> - **voice_volume** — NPC voice level (0.9-1.0)
> - **duck_music_for_voice** — lower music when NPCs speak? (usually true)
> - **crossfade_default_ms** — transition between tracks (2000-5000ms)

## Output: audio.yaml

```yaml
mood_tracks:
  {mood}:
    - path: audio/music/{mood}.ogg
      title: "{Evocative Title}"
      bpm: {N}

sfx_library:
  {category}:
    - audio/sfx/{sound}.ogg

creature_voice_presets:
  {creature}:
    creature_type: {type}
    description: "{voice description}"
    pitch: {0.5-1.5}
    rate: {0.5-1.5}
    effects:
      - type: {reverb|lowpass_filter|highpass_filter}
        params:
          {param}: {value}

mixer:
  music_volume: 0.4
  sfx_volume: 0.7
  voice_volume: 1.0
  duck_music_for_voice: true
  duck_amount_db: -12.0
  crossfade_default_ms: 3000

ai_generation:
  enabled: true
  model: musicgen_small
  max_generation_time_s: 15
  cache_generated: true
```

Save to: `genre_packs/{slug}/audio.yaml`

**Note:** Actual audio files (`.ogg`) are generated separately using ACE-Step. This step defines the structure and prompts. The mood_tracks paths are placeholders that will be populated during audio generation.

## SUCCESS CRITERIA

- At least 5 mood categories defined (4 standard + 1+ genre-specific)
- Each mood has a descriptive title and appropriate BPM
- SFX categories cover combat, environment, and genre-specific sounds
- Creature voice presets defined if genre has non-human NPCs
- Mixer settings are reasonable
- audio.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-tropes" next="step-15-tropes">
    Audio design locked in — continue to Narrative Tropes
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust the audio design
  </case>
  <case value="back-to-visual" next="step-13-visual">
    Back — audio design changes my visual direction
  </case>
</switch>
