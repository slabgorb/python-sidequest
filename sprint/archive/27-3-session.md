---
story_id: "27-3"
jira_key: "none"
epic: "27"
workflow: "tdd"
---
# Story 27-3: SOUL.md parser and injection

## Story Details
- **ID:** 27-3
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Stack Parent:** 27-2 (GamePromptComposer core and system prompt assembly)
- **Points:** 2

## Overview

Parse SOUL.md principles and inject them into the GamePromptComposer as agent-agnostic guidelines. Story 27-2 left a `soul_principles` placeholder; this story fills it in.

The SOUL.md file contains seven core principles that govern all agent behavior:
- Agency
- Living World
- Genre Truth
- Tabletop First, Then Better
- Cost Scales with Drama
- Diamonds and Coal
- The Test

This story creates a parser to extract these principles and makes them available to the prompt composer for injection into agent prompts.

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T12:26:05Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T12:26:05Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
