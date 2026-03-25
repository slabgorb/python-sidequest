---
story_id: "57-20"
jira_key: ""
epic: "57"
workflow: trivial
---
# Story 57-20: Audio autoplay gate

## Session Log

- **Setup**: Branch `feat/57-20-audio-autoplay-gate` created from `develop`
- **Scope**: Add `ensureResumed()` to AudioEngine, call it from ConnectScreen click handler, add visibility change listener

## Dev Assessment

**AC-1: AudioContext created on click** -- ConnectScreen `handleSubmit` calls `AudioEngine.getInstance().ensureResumed()` on form submission (user gesture). If the context is suspended, it resumes it. Best-effort with try/catch so audio issues never block game entry.

**AC-2: Suspended context resumes on tab return** -- `ensureResumed()` registers a `visibilitychange` listener that calls `ctx.resume()` when the tab becomes visible and the context is suspended. Listener registered once (idempotent guard).

**AC-3: Audio plays after gate** -- The singleton pattern (`getInstance()`) ensures the same AudioContext used by ConnectScreen is shared with `useAudio` hook, so all subsequent audio playback uses the already-resumed context.

**Additional changes:**
- Added `getInstance()` / `resetInstance()` singleton pattern to AudioEngine
- Updated `useAudio` hook to use `getInstance()` for shared context
- No new test failures introduced (all failures are pre-existing)

**Verdict:** All ACs met. Ready for review.

## Reviewer Assessment

**Verdict:** APPROVE

Quick self-review findings:
- `ensureResumed()` correctly guards on `ctx.state === "suspended"` before calling resume
- Visibility handler is registered once via boolean guard
- Error handling in ConnectScreen is best-effort (try/catch, never blocks entry)
- Singleton pattern is clean with test reset escape hatch
- No server-side changes, no layout changes -- scope is tight

### Subagent Results

| Agent | Result |
|-------|--------|
| Self-review | Trivial workflow -- self-review only. APPROVE |
