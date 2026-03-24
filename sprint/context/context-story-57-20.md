---
parent: context-epic-57.md
workflow: trivial
---
# Story 57-20: Audio autoplay gate — click-to-enter splash screen, AudioContext resume on gesture

## Business Context

Browsers block `AudioContext` creation and `autoplay` until a user gesture (click, tap, keypress). The ConnectScreen's "Click to enter the game" button (57-1) is already that gesture. This story ensures the AudioContext is created and resumed during that click handler, and adds a fallback mechanism for edge cases where the context is suspended.

This is a 1-point polish story. The ConnectScreen already exists. This story formalizes the audio unlock pattern and handles edge cases (tab backgrounding suspends AudioContext, returning to tab must resume it).

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|---------|
| `client/src/components/ConnectScreen.tsx` | Create/resume AudioContext in click handler |
| `client/src/audio/AudioEngine.ts` | Add `ensureResumed()` method, handle suspended state |

### Audio Unlock Pattern

```typescript
// In ConnectScreen click handler
const handleEnterGame = async () => {
  // Create AudioContext on user gesture
  const audioEngine = AudioEngine.getInstance();
  await audioEngine.ensureResumed();
  // Now connect and proceed
  onConnect(serverUrl, playerName);
};

// In AudioEngine
async ensureResumed(): Promise<void> {
  if (this.ctx.state === 'suspended') {
    await this.ctx.resume();
  }
}
```

### Tab Visibility Handling

When the user switches away from the tab, the browser may suspend the AudioContext. On return:

```typescript
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') {
    audioEngine.ensureResumed();
  }
});
```

### What NOT to Touch

- Server-side code — no changes
- ConnectScreen layout or player name logic — just add audio init to the click handler
- AudioEngine playback logic — just add the resume method

## Scope Boundaries

**In scope:**
- AudioContext creation on ConnectScreen click
- `ensureResumed()` method on AudioEngine
- Visibility change handler for tab backgrounding
- Fallback: if AudioContext is still suspended when audio tries to play, attempt resume

**Out of scope:**
- Audio playback logic (57-6, 57-7, 57-8)
- ConnectScreen redesign
- Audio permission prompts

## Dependencies

- **57-1** (React shell + ConnectScreen) — the click handler this story augments
- **57-6** (Web Audio engine) — the AudioEngine that needs resuming

## Integration Point

**Where does this get called?** `ConnectScreen.tsx` calls `AudioEngine.ensureResumed()` in its "Click to enter" handler. The `AudioEngine` (57-6) exposes `ensureResumed()`. The visibility change listener is registered by `AudioEngine` on initialization.

## AC Context

### AC-1: AudioContext created on click

**What:** Clicking "Click to enter the game" creates an AudioContext in "running" state.

**Verify:** Click the enter button. Assert `AudioEngine.getInstance().ctx.state === 'running'`.

### AC-2: Suspended context resumes on tab return

**What:** If the AudioContext was suspended (tab backgrounded), returning to the tab resumes it.

**Verify:** Create AudioContext. Simulate `visibilitychange` to hidden then visible. Assert `ctx.state === 'running'` after return.

### AC-3: Audio plays after gate

**What:** Audio playback calls succeed after the click-to-enter gesture.

**Verify:** Click enter button. Call `audioEngine.playMusic(testUrl)`. Assert no "AudioContext not allowed" errors.
