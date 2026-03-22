---
story_id: "37-8"
jira_key: "none"
epic: "37"
workflow: "tdd"
---

# Story 37-8: WIRING: Announce new abilities on Discord when tier advances

## Story Details
- **ID:** 37-8
- **Title:** WIRING: Announce new abilities on Discord when tier advances
- **Jira Key:** none
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Type:** feature
- **Epic:** 37 (Ability Validation — Keep Players Honest)
- **Stack Parent:** 37-7 (Update known_abilities when affinity tier advances) — merged to develop

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T00:00:00Z | - | - |

## Story Context

### What
When a player gains new abilities from a tier advancement, announce it on Discord. This is the "oh, at level 5 I got flight" moment.

### Where to Change
- `sidequest/discord/bot.py` — After orchestrator returns a response, check if any progression events (AffinityTierUpEvent) were generated.

### Format as Discord Embed
```
⬆️ Kael — Air Affinity: Storm (Tier 2)
New abilities unlocked:
• True flight (sustained, self-powered)
• Vacuum (remove air from a space)
• Weather sense (predict atmospheric changes)
• Tornado (directed funnel)
```

- Use embed color matching the element (Fire=red, Water=blue, Air=grey, Earth=green, Spirit=purple, Harmony=gold)
- For multiplayer: announce in party_channel AND the player's DM

### How Progression Events Reach Discord
- The orchestrator has a `_progression_events` buffer (orchestrator.py:454)
- After `handle_player_input()` returns, bot.py can check `orchestrator.consume_progression_events()` or similar
- If no such method exists, add one — pattern: buffer + drain

### Acceptance Criteria
- Tier advancement produces a Discord embed with new abilities listed
- Embed appears in game channel (single-player) or party + DM (multiplayer)
- Element-appropriate embed colors
- Test: mock a tier-up event, verify embed is sent

### Dependencies
- 37-7 (Update known_abilities when affinity tier advances) — **COMPLETE** — provides the AffinityTierUpEvent and ability list updates

## Key Files
- `sidequest/discord/bot.py` — Discord message handling
- `sidequest/orchestrator.py` — Where AffinityTierUpEvent is generated/buffered
- `sidequest/game/progression.py` — AffinityTierUpEvent and tier advancement logic
- `genre_packs/*/progression.yaml` — Source of ability text

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/ability_announce.py` - New module: AbilityAnnouncement dataclass, format_ability_embed(), ELEMENT_COLORS mapping
- `sidequest/orchestrator.py` - Added _ability_announcements buffer, consume_ability_announcements() drain method, _resolve_tier_label() helper, wired check_affinity_thresholds + update_abilities_on_tier_up into _bg_state_update
- `sidequest/discord/bot.py` - Added _send_ability_announcements() method, wired into single-player and multiplayer narration paths
- `tests/test_ability_announcement.py` - 12 tests covering embed format, element colors, empty abilities, buffer drain

**Tests:** 12/12 passing (GREEN)
**Branch:** feat/37-8-announce-abilities-discord-v2 (pushed)

**Handoff:** To next phase

## Delivery Findings

No upstream findings at this time.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- **Gap** (non-blocking): 37-7 feature branch was never merged to develop — only the sprint completion chore commit was merged. Cherry-picked the 37-7 commits (ef29750, 4fc6344) into this branch to have the prerequisite code. Affects `sidequest/game/progression.py` and `sidequest/orchestrator.py` (37-7 merge to develop should be verified). *Found by Dev during implementation.*

## Design Deviations

No design deviations at this time.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
