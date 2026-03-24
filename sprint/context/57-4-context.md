# Story 57-4: Genre CSS theming — load genre pack stylesheets as real CSS, CSS variable injection

## Acceptance Criteria

1. Genre packs can include a `theme.css` file with CSS custom properties
2. ThemeProvider component loads genre CSS and injects variables into :root
3. shadcn/ui components automatically pick up genre colors via CSS variables
4. Theme switches when genre changes (e.g., low_fantasy vs road_warrior)
5. Fallback to default theme when no genre CSS provided
6. All components have vitest tests

## Technical Approach

### Stack
- React context provider for theme state
- Dynamic CSS injection via style element or CSS variables
- Genre pack theme files loaded from server

### Key Files
- `client/src/providers/ThemeProvider.tsx` — context provider for genre theming
- `client/src/providers/__tests__/ThemeProvider.test.tsx` — tests
- Genre packs provide `theme.css` with CSS custom properties

### Constraints
- Must work with shadcn/ui's CSS variable system (--primary, --secondary, etc.)
- Theme switch must not cause flash of unstyled content
- 3 points — moderate complexity with CSS variable mapping
