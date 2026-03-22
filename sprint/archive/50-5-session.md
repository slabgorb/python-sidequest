---
story_id: "50-5"
jira_key: ""
epic: "50"
workflow: "tdd"
---
# Story 50-5: Image delivery via HTTP static file serving

## Story Details
- **ID:** 50-5
- **Jira Key:** (not created)
- **Workflow:** tdd
- **Epic:** 50 - Custom Client: Game Server & Protocol
- **Points:** 2
- **Priority:** P1
- **Status:** backlog → in_progress
- **Stack Parent:** none

## Acceptance Criteria

1. **HTTP static file route** — Game server exposes `/images/{image_id}.png` route serving rendered images from cache
2. **Image caching** — Narration images are rendered and cached locally with stable filenames (scene ID + genre pack hash)
3. **GameMessage payload** — `GameMessage.image_url` field added; clients receive URL instead of raw image data
4. **Client integration** — PySide6 client fetches and displays images from the game server URL
5. **Fallback handling** — If image fetch fails, client continues with text narration (image is non-blocking)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T17:45:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T17:45:00Z | - | - |

## Story Context

### What We're Building

The custom game client displays narration as a flowing illustrated book. When the Narrator describes a scene, an image illustrates it inline. Currently, narration images are rendered by the Orchestrator and stored in memory or disk. This story connects the server's image cache to the client via HTTP static file serving.

**Scope:** Game server-side only (client integration is wiring, not new logic).

### Key Design Points (from ADR-0001)

1. **Principle: Don't Touch the Orchestrator** — The Orchestrator already renders images. We're just exposing them via HTTP instead of embedding raw data.

2. **Principle: Audio is Local, Images Too** — Each client fetches images independently. The server caches and serves; clients display. No shared state on images.

3. **GameMessage protocol** — The message payload changes:
   - Old: `GameMessage.image` → raw image bytes
   - New: `GameMessage.image_url` → `"http://server:port/images/scene-001.png"`

### Dependencies

- **Upstream:** Story 50-2 (WebSocket server) is complete; this builds on the existing server infrastructure
- **Downstream:** Story 50-7+ (PySide6 client) will consume image URLs from GameMessage
- **No Jira ticket:** This is Keith's personal project (not tracked in team Jira)

### Testing Strategy (RED Phase)

1. **Test image cache key generation** — Stable filenames (scene ID + genre hash)
2. **Test HTTP route serves images** — GET `/images/{id}.png` returns PNG bytes + content-type
3. **Test GameMessage serialization** — `image_url` field is present and correctly formatted
4. **Test image fetch with retries** — Client-side test for handling transient failures
5. **Test cache invalidation** — Switching genre packs invalidates old images

### Implementation Approach (GREEN Phase)

1. **Add ImageCache class** — Manage rendered images with TTL + genre invalidation
2. **Add HTTP static route** — `aiohttp` route handler for `/images/{id}.png`
3. **Update GameMessage** — Add `image_url: str | None` field
4. **Update Orchestrator** — Set `image_url` in GameMessage when image is available
5. **Add client-side image fetch** — (Wire in PySide6 later; for now, tests mock the fetch)

## Delivery Findings

No upstream findings at setup. Context is clear from ADR and PRD.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

None yet. Spec is clear.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
