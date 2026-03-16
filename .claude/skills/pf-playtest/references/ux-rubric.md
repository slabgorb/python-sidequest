# UX Assessment Rubric

Used by the UX Designer observer during `--ux-review` playtests. Each screen capture is assessed across 5 categories using a Good/Bad/Ugly scale.

## Categories

### LAYOUT
Visual hierarchy and spatial organization.

| Rating | Description |
|--------|-------------|
| **Good** | Clear hierarchy, logical grouping, consistent alignment |
| **Bad** | Cramped or wasteful spacing, unclear grouping |
| **Ugly** | Overlapping elements, broken alignment, chaotic structure |

### DENSITY
Information quantity relative to available space.

| Rating | Description |
|--------|-------------|
| **Good** | Right amount of info for the context — scannable at a glance |
| **Bad** | Too sparse (feels empty) or too cluttered (feels overwhelming) |
| **Ugly** | Wall of text, information overload, impossible to parse |

### READABILITY
Text clarity, labeling, and formatting.

| Rating | Description |
|--------|-------------|
| **Good** | Scannable text, clear labels, consistent formatting |
| **Bad** | Jargon-heavy, unclear labels, inconsistent style |
| **Ugly** | Bad contrast, broken formatting, unreadable content |

### DECORATION
Use of borders, icons, emoji, and visual embellishments.

| Rating | Description |
|--------|-------------|
| **Good** | Borders and decoration serve a clear purpose (grouping, emphasis) |
| **Bad** | Unnecessary ornamentation that adds no information |
| **Ugly** | Decoration obscures content, visual noise dominates |

### FLOW
User navigation and progression clarity.

| Rating | Description |
|--------|-------------|
| **Good** | Obvious next action, clear prompts, logical progression |
| **Bad** | Unclear what to do next, ambiguous prompts |
| **Ugly** | Dead ends, confusing transitions, contradictory cues |

## Assessment Format

For each screen capture, the UX observer produces:

```markdown
### Screen: {step_name}

| Category | Rating | Finding |
|----------|--------|---------|
| LAYOUT | Good/Bad/Ugly | Specific observation |
| DENSITY | Good/Bad/Ugly | Specific observation |
| READABILITY | Good/Bad/Ugly | Specific observation |
| DECORATION | Good/Bad/Ugly | Specific observation |
| FLOW | Good/Bad/Ugly | Specific observation |

**Summary:** One-line overall assessment.
**Priority fix:** The single highest-impact issue to address (if any).
```

## Scoring

Each "Good" = 2 points, "Bad" = 1 point, "Ugly" = 0 points.
Per-screen max = 10 points (5 categories x 2).
Overall UX score = average across all screens, normalized to 0-10 scale.
