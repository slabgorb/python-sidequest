# Bug Coordination — SQ1 + SQ2 — 2026-03-22

## SQ2 SM CLAIMING (do not touch):

1. **Voice channel connection** — bot connects to stage but speaker fails. Need to try regular voice channel with DAVE. Files: `discord/bot.py` (find_voice_channel priority), `discord/voice_adapter.py`
2. **Visual map rendering** — `/map` returns text not image. Tier 1 gate failing. Files: `discord/commands/map.py`, `main.py`
3. **DISCORD_PRESET wiring verification** — verify preset env var works in Discord mode. Files: `main.py`

## SQ1 SM — CLAIMED (working now):

1. Channel.send() wrong signature — `orchestrator.py:732` → story 32-15 (trivial)
2. encounter_base_tension unwired → story 32-14 (trivial)
3. hp_formula unwired → story 32-14
4. GenrePack.voice_presets unwired → story 32-14
5. required_voice_models unwired → story 32-14
6. banned_spells / custom_rules unwired → story 32-14

## DONE (do not re-fix):

- discord.py migration (committed)
- _voice_is_active = False (committed)
- TEXT_OVERLAY rule (committed)
- WorldStatePatch type coercion (committed)
- All 15 fixes from earlier session (committed)
