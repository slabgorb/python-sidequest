# Playtest Report Schema

Reports are saved as YAML to `.scratch/playtest-reports/{timestamp}-{genre}.yaml`.

## Schema

```yaml
# Playtest Report
# Generated: {ISO8601 timestamp}

metadata:
  timestamp: "2026-03-16T14:30:00Z"
  genre: "low_fantasy"
  duration_seconds: 120
  ux_review: false          # true if --ux-review was used
  playbook: "default"       # or path to custom playbook

steps:
  - name: "Launch App"
    status: pass             # pass | fail | warn | skip
    action: 'send "sidequest --genre low_fantasy"'
    expected: "character"
    actual: "Welcome to Sidequest! Let's create your character..."
    timing:
      started_at: "2026-03-16T14:30:01Z"
      first_response_ms: 2100
      total_ms: 3500
    screen_capture: |
      ┌─ Sidequest ─────────────────────┐
      │ Welcome to Sidequest!            │
      │ Let's create your character...   │
      └─────────────────────────────────┘
    notes: ""                # agent observations

  - name: "Enter Name"
    status: pass
    action: 'send "Thrain Ironforge"'
    expected: "class"
    actual: "Great name! Now choose your class..."
    timing:
      started_at: "2026-03-16T14:30:05Z"
      first_response_ms: 5200
      total_ms: 6000
    screen_capture: |
      ...
    notes: ""

scores:
  responsiveness:
    value: 8
    rationale: "UI renders consistently under 2s. LLM responses within 8s. No stuck states."
  coherence:
    value: 7
    rationale: "Character creation flowed logically. Narrative referenced character name correctly."
  engagement:
    value: 6
    rationale: "Narrative was genre-appropriate. Choices felt meaningful but limited in variety."
  polish:
    value: 7
    rationale: "Clean formatting throughout. Box-drawing rendered correctly. Minor extra whitespace."
  weighted_total: 70.0       # (8+7+6+7) x 2.5

timing_summary:
  total_duration_ms: 120000
  avg_first_response_ms: 3500
  max_first_response_ms: 8200
  steps_completed: 7
  steps_total: 7

# Only present if --ux-review was used
ux_findings:
  screens:
    - step: "Launch App"
      layout: "Good"
      density: "Good"
      readability: "Good"
      decoration: "Bad"
      flow: "Good"
      finding: "Welcome border is decorative-only — consider removing"
      priority_fix: "Remove outer border on welcome screen"
    - step: "Enter Name"
      layout: "Good"
      density: "Good"
      readability: "Bad"
      decoration: "Good"
      flow: "Good"
      finding: "Class options could use clearer formatting"
      priority_fix: "Add numbered list for class selection"
  ux_score: 8.0              # Average across screens, normalized to 0-10
  summary: "Generally clean UI. Main issues: unnecessary decoration on welcome, class selection readability."

errors: []                    # List of errors encountered during playtest
```

## File Naming Convention

```
.scratch/playtest-reports/{ISO8601-timestamp}-{genre}.yaml
```

Examples:
- `2026-03-16T143000Z-low_fantasy.yaml`
- `2026-03-16T150000Z-sci_fi.yaml`

## Aggregation

Multiple reports in the same directory can be compared by:
- `weighted_total` across genres
- `timing_summary.avg_first_response_ms` for performance regression
- `ux_findings.ux_score` for visual quality tracking
