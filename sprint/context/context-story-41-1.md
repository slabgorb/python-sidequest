---
workflow: tdd
---

# Story 41-1: Player identity by Discord user ID — prevent duplicate characters on reconnect

## Business Context

During the 2026-03-22 playtest, one player (James) ended up with two characters (Won Pyro and Won Pyru) because the bot uses `message.author.display_name` to match players to characters. Discord's `display_name` returns the server nickname when the member cache is warm, but falls back to the global username when it isn't — such as immediately after a bot reboot. James's server nickname was "James" but his global username was "Jamestronic", so after a reboot the bot saw a "new" player and kicked off character creation again.

This is the root cause of phantom/duplicate characters. Player identity must be keyed on the immutable Discord user ID (`message.author.id`), not any display name variant.

## Technical Guardrails

- **Modify:** `sidequest/discord/bot.py` — lines ~649 and ~766 where `player_name = message.author.display_name` is used for character lookup. Replace the match key with `message.author.id`.
- **Modify:** `sidequest/game/character.py` — add a `user_id: str | None` field to the character model. This is the stable identity key. `player_name` remains for display purposes only.
- **Modify:** `sidequest/discord/commands/inventory.py` and `sidequest/discord/commands/shop.py` — these also match on `player_name`. Update to match on `user_id`.
- **Preserve:** `player_name` field for display — it should still be set (to display_name at creation time) but never used for identity matching.
- **Migration:** Existing save files without `user_id` should fall back to `player_name` matching, then backfill `user_id` on first match.

## Scope Boundaries

**In scope:**
- Add `user_id` field to character model
- Change all player-to-character lookups from `player_name` to `user_id`
- Migration path for saves without `user_id`
- Tests proving reconnect with different display_name finds the same character

**Out of scope:**
- Character merging/deduplication (that's 41-4)
- Multi-client identity (non-Discord clients) — future concern
- Changing how character creation is triggered (just how existing characters are found)

## AC Context

1. **User ID stored on character creation:** When a new character is created via Discord, `character.user_id` is set to `str(message.author.id)`. Verify by creating a character and checking the saved state.

2. **Reconnect with different display_name finds existing character:** When a player's `display_name` changes (nickname vs username), the bot still finds their character by `user_id`. Verify by creating a character, changing the mock user's display_name, and confirming no duplicate creation.

3. **Legacy save migration:** When loading a save file where characters have no `user_id`, the bot matches by `player_name` on first interaction and backfills `user_id`. Subsequent lookups use `user_id`.

4. **All command lookups use user_id:** `/inventory`, `/shop`, and any other player-specific commands find the character by `user_id`, not `player_name`.

## Assumptions

- Discord user IDs are stable 64-bit integers, unique per user globally
- `message.author.id` is always available, even when member cache is cold
- The character model uses Pydantic and adding an optional field is backward-compatible with existing saves
