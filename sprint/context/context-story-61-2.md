---
parent: context-epic-61.md
workflow: trivial
---

# Story 61-2: Narrator MUST-weave instruction — scene directive prompt rules

## Business Context

Story 61-1 creates the scene directive block. This story adds the narrator instruction that makes the directive mandatory. Without this instruction, the narrator will treat the directive as more optional context — which is exactly the current problem.

## Technical Guardrails

- **Key file to modify:**
  - `sidequest/agents/narrator.py` — append to `NARRATOR_SYSTEM_PROMPT` (the base narrator system prompt string)

- **Instruction to add:**
  ```
  [SCENE DIRECTIVE]
  When a SCENE DIRECTIVE block is present, you MUST incorporate at least one
  active event into your response. Describe it as something happening in the
  world — not as narration aimed at the player, but as reality unfolding.
  The player walks into a scene already in progress.

  Weave events naturally into the scene. Do not announce them as system events.
  Wrong: "EVENT: The Inquisition has arrested a hedge witch."
  Right: "Smoke curls from the village square. A crowd has gathered — the Veil
  is burning someone again."

  If multiple events are active, choose the most relevant to the current scene.
  You do not need to include all of them — at least one.

  If no SCENE DIRECTIVE is present, narrate normally.
  ```

- **Do NOT touch:**
  - `format_scene_directive()` (61-1)
  - Genre-specific prompt extensions in `prompts.yaml`

## Scope Boundaries

**In scope:**
- Narrator system prompt addition
- Test: verify NARRATOR_SYSTEM_PROMPT contains scene directive instruction

**Out of scope:**
- Scene directive formatting (61-1)
- Genre-specific narrator tone adjustments

## Acceptance Criteria

- [ ] `NARRATOR_SYSTEM_PROMPT` includes scene directive handling instruction
- [ ] Instruction uses mandatory language ("MUST incorporate")
- [ ] Instruction includes example of correct vs incorrect narration style
- [ ] Instruction handles the "no directive present" case gracefully
