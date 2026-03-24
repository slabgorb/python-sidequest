---
story_id: "58-5"
jira_key: null
epic: "58"
workflow: "tdd"
---
# Story 58-5: Extract MediaPipelineFactory

## Story Details
- **ID:** 58-5
- **Title:** Extract MediaPipelineFactory — _init_audio_pipeline and _init_voice_pipeline as lazy factories
- **Jira Key:** N/A (personal project)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 3
- **Priority:** p1

## Context
Epic 58 decomposes the Orchestrator god object into hierarchical services. This story extracts audio/voice pipeline initialization into a dedicated MediaPipelineFactory that constructs pipelines lazily on demand, removing initialization responsibility from the Orchestrator.

Related work:
- 58-1: Extract ClaudeAgent (done)
- 58-2: Lazy genre binding (done)
- 58-3: Extract PromptBuilder (done)
- 58-4: Extract StateUpdateProcessor (done)

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-24T15:15:02Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Delivery Findings

No upstream findings yet.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/media/pipeline_factory.py` - New MediaPipelineFactory class with init_audio() and init_voice()
- `sidequest/orchestrator.py` - Import factory, delegate pipeline init in bind_genre(), backward-compat attribute copy

**Tests:** 32/32 passing (GREEN), 7833/7833 existing tests passing
**Branch:** feat/58-5-extract-media-pipeline-factory (pushed)

**Handoff:** To next phase (review)