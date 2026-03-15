---
story_id: "4-1"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-1: Textual App Skeleton with CSS Layout

## Story Details
- **ID:** 4-1
- **Title:** Textual App Skeleton with CSS Layout
- **Workflow:** tdd
- **Points:** 3
- **Priority:** P1
- **Epic:** 4 (Terminal UI)
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T18:53:02Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T18:53:02Z | - | - |

## Acceptance Criteria

1. **Textual App Class** — `SidequestApp` extends `textual.app.App` with custom CSS-based layout
2. **CSS Layout File** — `sidequest/ui/styles.css` defines the main screen structure with panels
3. **Panel Structure** — Five panels defined: narrative, party_status, input_widget, image_panel, and info_bar
4. **Narrative Panel** — Panel for RichLog-style output (no scrolling behavior yet, just structure)
5. **Party Status Panel** — Panel for character/party info display (static layout, no live updates yet)
6. **Input Widget** — Panel for text input (no command processing yet, just capture)
7. **Image Panel** — Panel for image display placeholder (basic structure, no actual image display yet)
8. **Info Bar** — Footer status indicator panel
9. **Responsive CSS** — Layout adapts gracefully to terminal resize via CSS media queries
10. **App Initialization** — App runs from `sidequest/__main__.py` or CLI with no arguments, displaying the default layout
11. **No External Game Loop** — This story establishes UI structure only; game loop integration deferred to 4-5

## Story Description

This is the foundational story for the Terminal UI epic. It creates:

- **SidequestApp** (main Textual app class) with CSS-based layout
- **CSS styling** in `sidequest/ui/styles.css` that defines five responsive panels
- **Static panel structure** — panels are defined and laid out, but have minimal content
- **No game integration** — this story is purely UI skeleton; game loop wiring happens in 4-5

The app should be startable via:
```bash
python -m sidequest
```

And display a multi-panel layout with proper CSS-based spacing and borders.

## Delivery Findings

No upstream findings.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
