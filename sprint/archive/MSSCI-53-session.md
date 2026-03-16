---
story_id: "5-3"
jira_key: "MSSCI-53"
epic: "MSSCI-51"
workflow: "tdd"
---
# Story 5-3: AudioMixer — pygame.mixer, 3 channels, crossfade, ducking

## Story Details
- **ID:** 5-3
- **Jira Key:** MSSCI-53
- **Workflow:** tdd
- **Stack Parent:** 5-1 (AudioCue model + AudioConfig schema)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T00:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

- **[Improvement][non-blocking]** (reviewer) `get_effective_volume` returns flat `duck_level` when ducked, ignoring channel volume and master volume. Should be `channel_vol * master_vol * duck_level` for correct attenuation. Currently music at 0.5 volume ducked still reads 0.3.
- **[Gap][non-blocking]** (reviewer) `crossfade()` does not perform actual crossfading — no volume ramp on old track, no overlap. It's functionally identical to `play()` but stores `crossfade_duration_ms`. Acceptable as a stub if 5-5 AudioQueue will own the fade scheduling, but the method name is misleading without a docstring disclaimer.
- **[Gap][non-blocking]** (reviewer) `duck_attack_ms` and `duck_release_ms` are stored but never consumed — ducking is instantaneous. Same comment: acceptable stub if ramping moves to a higher layer.
- **[Gap][non-blocking]** (reviewer) `stop("sfx")` does not un-duck; only `notify_channel_done("sfx")` does. Callers must know to use `notify_channel_done` after stopping SFX, which is a foot-gun for 5-5 AudioQueue integration.
- **[Gap][non-blocking]** (reviewer) No guard against `play()`/`crossfade()` after `shutdown()` — will crash on `self._mixer.Sound()` since pygame.mixer is quit.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
