---
story_id: "18-16"
jira_key: ""
epic: "18"
workflow: "tdd"
---

# 18-16: Route TTS voice through AudioMixer for unified volume control

## Story
TTS audio currently bypasses AudioEngine entirely — useGameSocket.ts creates a fresh
AudioContext per binary frame and plays directly. AUDIO_CUE messages use HTMLAudioElement
via useAudioCue.ts, also bypassing AudioEngine. AudioStatus.tsx UI exists but is wired
to dead no-op props. This story wires all audio through the existing AudioEngine mixer.

## Phases
- [ ] setup
- [ ] red
- [ ] green
- [ ] spec-check
- [ ] verify
- [ ] review
- [ ] spec-reconcile
- [ ] finish
