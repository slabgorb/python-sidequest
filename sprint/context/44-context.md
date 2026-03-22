# E44: Custom Client: Asymmetric Information -- Epic Context

## 1. Epic Overview

E44 delivers the killer feature of the custom client: each player receives their own version of reality, silently. `PerceptionRewriter` already produces a `dict[str, str]` of per-player narration — the custom client makes this native by having each WebSocket deliver only its player's stream. This epic adds the structured output model, whisper rendering, and private audio that make asymmetric information impossible in Discord.

The four stories progress from wiring the existing perception pipeline into the server delivery layer, to formalizing narration structure with `NarrationSegment`, to rendering private whisper blocks inline in the narrative panel, to playing private TTS audio only in one player's headphones.

**Design reference:** The Young Lady's Illustrated Primer — each player has their own copy. Most pages are identical. A charmed player's pages show the merchant warmly; everyone else's pages show the knife. The player has no idea their book is different.

**Guiding principle: Silent asymmetry is absolute.** There are no UI indicators that narration differs between players. No "[The Narrator shared something with Kael]" signals. The UX design document (`.session/ux-asymmetric-client-design.md`) proposed information signaling in Pattern 5 — this was explicitly rejected in the ADR. Information revelation happens only through in-fiction narration.

### What "Done" Looks Like

- Server sends each connected client only its player's narration slice from `PartyResponse.narration`
- `NarrationSegment` is a Pydantic model with `text`, `audience: list[str] | None`, and `segment_type` fields, stored in `sidequest/server/narration.py`
- Whisper segments render inline in the narrative panel with a left accent-border in the genre's accent color, using CSS class `.whisper`
- When a whisper is targeted to one player, that player's local TTS reads it aloud; no other client plays audio for that segment
- No visual indicator, chrome, or notification is emitted to non-whisper players
- Status effects in the party status panel display using genre-defined labels (e.g., "Enchanted" not "CHARMED")

## 2. Dependencies

### Hard Dependencies

| Dependency | File | Status | Why |
|---|---|---|---|
| `PerceptionRewriter.rewrite_for_players()` | `sidequest/discord/perception.py` | Done | Returns `PartyResponse.narration: dict[str, str]` — the per-player text the server will route |
| `GameServer` (WebSocket server) | `sidequest/server/app.py` | E41 | Server must exist before narration delivery can be wired |
| `NarrativeView` (PySide6 client) | `sidequest/client/narrative_view.py` | E42 | Client panel must exist to receive and render narration blocks |
| `LocalVoiceAdapter` | `sidequest/voice/local_adapter.py` | Done | Handles local TTS playback — called by client for whisper audio |
| `VoiceRouter` + TTS pipeline | `sidequest/voice/router.py` | Done | Routes narration text to voice presets for synthesis |
| Genre CSS theming (`generate_web_theme_css`) | `sidequest/ui/web_theme.py` | E43 | Whisper block styling references `--accent` CSS variable from genre theme |

### Downstream Dependents

| Epic | What It Needs from E44 |
|---|---|
| E45 (Audio Experience) | `NarrationSegment.segment_type` informs which segments trigger TTS synthesis and which trigger audio cues |
| E47 (Aside / Secret Notes) | The `aside` parameter on player actions uses the same `NarrationSegment` audience tag model for Narrator responses |

### External Dependencies

None. This epic uses only existing Python packages and the built infrastructure.

## 3. Design Decisions

### 3.1. NarrationSegment Lives in `sidequest/server/narration.py`

The `NarrationSegment` model is a server/protocol concern, not a game logic concern. It is not part of `PerceptionRewriter` (which still returns `dict[str, str]`) — it is the structured representation of narration *after* the server wraps it for delivery to the client. The server assembles a `list[NarrationSegment]` from the plain text, tagging whisper passages that the Narrator agent marks with audience intent.

### 3.2. PerceptionRewriter is Unchanged

`PerceptionRewriter` continues to return `PartyResponse(narration: dict[str, str], true_narration: str)`. The server reads `result.narration[player_id]` to get each player's text and sends it over their WebSocket. The `NarrationSegment` model is the output format on the wire, not the internal processing format. This preserves the ADR principle: don't touch the Orchestrator (again).

### 3.3. Whisper Detection via Narrator Agent Markup

The Narrator agent can emit whisper-tagged segments using a lightweight markup convention (e.g., `[WHISPER:player_id]...[/WHISPER]`). The server's `NarrationParser` strips this markup and produces `NarrationSegment` objects with `audience=["player_id"]` and `segment_type="whisper"`. Untagged text becomes `segment_type="shared"` with `audience=None`.

This avoids changing the Narrator system prompt for the basic wiring story (44-1) and defers whisper markup parsing to story 44-2.

### 3.4. Whisper TTS is Client-Local

The server sends a `VOICE_TEXT` message to the whisper recipient only. No other client receives that message. The recipient's local TTS pipeline synthesizes and plays the audio. This is already how `NARRATION` delivery works — the server just routes `VOICE_TEXT` to the same targeted player_id. No new transport mechanism is needed.

### 3.5. Silent Asymmetry Overrides UX Pattern 5

The UX design document proposed signal indicators ("[The Narrator shared something with Kael]"). This was rejected in the ADR. The implementation must not emit any broadcast signal when a whisper is sent. Non-recipients see nothing. The delta in their experience is pure silence — which is the design intent.

## 4. Story Breakdown

| Story | Pts | Priority | Description |
|---|---|---|---|
| 44-1 | 2 | P1 | Per-client narration delivery via PerceptionRewriter — server routes `PartyResponse.narration[player_id]` to each WebSocket |
| 44-2 | 3 | P1 | NarrationSegment structured output model with audience tags — parser, Pydantic model, server wrapping |
| 44-3 | 2 | P1 | Whisper text blocks in narrative panel — inline `.whisper` CSS class, accent-border, only recipient sees it |
| 44-4 | 3 | P1 | Whisper TTS — `VOICE_TEXT` routed to one client only, local TTS plays privately in headphones |

**Total: 10 points**

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| Narrator agent doesn't reliably emit whisper markup | Medium | Story 44-2 includes fallback: if no markup, treat entire segment as `shared`. Whispers are optional enrichment, not required for basic asymmetric delivery. |
| Whisper TTS creates noticeable audio silence for non-recipients | Low | Non-recipients simply do not receive the `VOICE_TEXT` message. Their audio experience is unaffected. |
| Client renders whisper block before verifying it belongs to this player | Low | Server only sends whisper-tagged `NarrationSegment` to the target player's WebSocket. Client does not need to filter. |
| PerceptionRewriter fallback on rewrite failure sends `true_narration` to all | Low | Existing behavior — already handles this gracefully with logging. No new risk. |
| Genre theme CSS missing `--accent` variable when whisper border renders | Low | `generate_web_theme_css()` in E43 always emits `--accent`. Add a safe fallback color in the `.whisper` CSS rule. |

## 6. Testing Strategy

- **Unit tests for `NarrationSegment`:** Verify Pydantic validation, `audience=None` for shared segments, `audience=["player_id"]` for whispers, `segment_type` enum correctness.
- **Unit tests for `NarrationParser`:** Verify `[WHISPER:player_id]` markup is stripped and produces correct segments; untagged text produces shared segments.
- **Server routing tests:** Mock `WebSocket` per player. Verify that whisper segments are sent only to the target player's socket, not broadcast to all.
- **Client rendering tests:** Verify that narration blocks with `segment_type="whisper"` receive the `.whisper` CSS class in the rendered HTML; shared blocks do not.
- **TTS routing tests:** Verify that `VOICE_TEXT` messages are only sent to the whisper recipient player_id; no other player receives the message.
- **Integration:** Run a 2-player server session. Deliver a whisper targeted to player A. Verify player B's client does not receive `VOICE_TEXT` or any whisper `NarrationSegment`.
