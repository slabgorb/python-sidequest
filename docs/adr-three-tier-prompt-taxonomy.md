# ADR: Three-Tier Rule Taxonomy for Prompt Assembly

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Agent system prompts need rules at different priority levels. "Never control the player character" is non-negotiable. "End each response with a narrative hook" is important but can bend. "Use sensory grounding in descriptions" is a style preference. Treating all rules equally leads to either over-rigid agents (everything is a MUST) or under-constrained agents (everything is a SHOULD).

Additionally, genre packs need to override or extend rules without touching core agent code. A horror genre might add "describe threats indirectly — suggest rather than show" as a firm rule that doesn't exist in the base set.

## Decision

**Rules are organized into three tiers: Critical, Firm, and Coherence. Genre packs can override any tier by rule name.**

### Tier Definitions

| Tier | Binding | Description | Example |
|------|---------|-------------|---------|
| **Critical** | MUST obey — violation is a bug | Universal rules that apply to all agents always | `agency`: Never write the player character acting |
| **Firm** | SHOULD follow — can bend under pressure | Agent-specific behavioral rules | `living-world`: NPCs act independently between scenes |
| **Coherence** | Style guidance — shapes tone | Aesthetic and tonal preferences | `detail-weight`: Match description depth to significance |

### Rule Definition

```python
@dataclass
class RuleDefinition:
    name: str       # Unique identifier, used for genre override matching
    text: str       # The rule text injected into the prompt
```

### Base Rules

Critical rules are universal — all agents get them:
- `agency` — never control the player character
- `no-invented-history` — don't invent backstory the player didn't establish
- `output-format` — response format constraints

Firm rules are per-agent — assigned based on agent role:
- Narrator: `living-world`, `genre-truth`, `forward-momentum`
- Combat: `mechanical-grounding`, `genre-truth`
- NPC: `living-world`, `genre-truth`
- World State: `living-world`, `state-consistency`

Coherence rules are shared aesthetic guidance:
- `detail-weight`, `brevity`, `sensory-grounding`

### Genre Pack Override

Genre packs declare `rule_tiers` in `prompts.yaml`:

```yaml
rule_tiers:
  critical:
    - name: agency
      text: "Custom agency text for this genre..."
  firm:
    - name: horror-indirect
      text: "Describe threats indirectly — suggest rather than show."
  coherence:
    - name: brevity
      text: "Keep responses under 200 words. This genre favors terse prose."
```

**Merge strategy:** Genre rules override base rules by matching `name`. New names are added. This allows a genre to:
- Soften a firm rule (rewrite the text)
- Add genre-specific rules (new name)
- Override coherence tone (same name, different text)
- Cannot remove critical rules — only rewrite them (critical rules always exist)

### Before-You-Respond Verification

The prompt composer appends a `<before-you-respond>` block listing all critical rules with a verification instruction. The agent is told to check each critical rule before returning its response. This doubles as an attention anchor in the LATE zone.

## Consequences

**Positive:**
- Clear priority hierarchy — agents know what's non-negotiable vs. flexible
- Genre packs customize agent behavior without code changes
- Override-by-name is simple and predictable
- The three tiers map naturally to how human DMs think: hard rules, guidelines, style

**Negative:**
- More complex than a flat rule list
- Genre authors need to understand the tier system to write effective overrides
- Critical rules can be rewritten (not removed) by genre packs — a malicious pack could weaken agency protection. Mitigation: validation in GenrePackLoader
