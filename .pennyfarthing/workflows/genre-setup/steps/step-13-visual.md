# Step 13: Visual Style & Theme

<purpose>
Define the genre's visual identity: art direction for image generation (SDXL/Flux), prompt style suffix, negative prompt, location tag overrides, and the UI color palette for the Rich terminal interface.
</purpose>

<instructions>
1. Review the genre vision from step 1
2. Elicit art direction (style, medium, mood)
3. Write the positive_suffix for image generation prompts
4. Write the negative_prompt to steer away from unwanted aesthetics
5. Define visual_tag_overrides for key locations
6. Choose a UI color palette (hex colors for Rich terminal)
7. Write visual_style.yaml and theme.yaml
</instructions>

<output>
- Art direction established
- positive_suffix and negative_prompt written (token-limited)
- Location tag overrides defined
- UI color palette chosen
- `genre_packs/{slug}/visual_style.yaml` written
- `genre_packs/{slug}/theme.yaml` written
</output>

## How Visual Style Works

The `visual_style.yaml` controls how SDXL/Flux generates images for this genre:

- **positive_suffix** — appended to every image prompt (under ~40 tokens)
- **negative_prompt** — excluded from generation (under ~45 tokens)
- **preferred_model** — `sdxl` or `flux`
- **visual_tag_overrides** — per-location description overrides (under ~18 tokens each)

The `theme.yaml` controls the Rich terminal UI colors.

## Token Budget Constraints

SDXL uses CLIP with a 77-token limit per encoder. The PromptComposer builds prompts as:

```
[scene subject] + [location tag] + [positive_suffix]
```

Budget allocation:
- Scene subject: ~20 tokens
- Location tag: ~18 tokens
- Style suffix: ~40 tokens
- **Total: ~77 tokens**

Keep your positive_suffix and negative_prompt SHORT.

## Reference: Existing Visual Styles

### low_fantasy
```yaml
positive_suffix: >-
  watercolor painting on rough paper, soft washes,
  visible paper texture, warm muted palette

negative_prompt: >-
  photorealistic, glossy, 3d render, digital art,
  smooth skin, airbrushed, photograph, sharp focus

preferred_model: sdxl
```

### elemental_harmony
```yaml
positive_suffix: >-
  anime illustration, bold ink lines, cel shading,
  dynamic poses, vibrant color palette

negative_prompt: >-
  photorealistic, western comic, 3d render,
  dull colors, static pose, photograph
```

## Elicitation Questions

### 1. Art Direction

> What visual style represents this genre? Choose one or describe your own:
>
> | Style | Description | Best For |
> |-------|-------------|----------|
> | Watercolor | Soft washes, paper texture, warm tones | Low fantasy, pastoral |
> | Anime/Cel | Bold lines, flat color, dynamic poses | Action, martial arts, elemental |
> | Ink Wash | East Asian brush painting, dramatic contrast | Samurai, wuxia, meditative |
> | Oil Painting | Rich color, dramatic lighting, classical | High fantasy, epic |
> | Pixel Art | Retro gaming aesthetic, limited palette | 8-bit nostalgia, retro sci-fi |
> | Photorealistic | Cinematic, detailed, dramatic lighting | Modern horror, thriller |
> | Woodcut/Linocut | Bold lines, limited palette, folk art | Dark fairy tale, myth |
> | Neon/Cyberpunk | High contrast, neon accents, dark backgrounds | Cyberpunk, dystopia |
> | Sketch/Pencil | Rough lines, crosshatching, raw feel | Gritty, noir, journal |
>
> What style fits your genre?

### 2. Positive Suffix (Under 40 Tokens)

> Based on the art direction, write the style suffix. This is appended to every image prompt. Examples:
>
> - "watercolor painting on rough paper, soft washes, visible paper texture, warm muted palette"
> - "anime illustration, bold ink lines, cel shading, dynamic poses, vibrant color palette"
> - "dark ink wash on rice paper, dramatic shadows, minimal color, bold brushstrokes"

### 3. Negative Prompt (Under 45 Tokens)

> What should the image model AVOID? List aesthetics that would break the genre's visual identity:
>
> - "photorealistic, glossy, 3d render, digital art, smooth skin, airbrushed, photograph"
> - "western comic, dull colors, static pose, watercolor, soft edges"

### 4. Preferred Model

> - **sdxl** — better for painterly, stylized, artistic styles
> - **flux** — better for text overlays and photorealistic; forced for cartography

### 5. Location Tag Overrides

> For each common location type, write a short visual description (~18 tokens max). These replace the default location tags in the image prompt.
>
> Common locations to define:
> tavern, forest, dungeon, castle, market, cave, temple, battlefield, road, camp, swamp, ruins, village, mine
>
> Adjust this list to fit your genre (e.g., replace "tavern" with "cantina" or "teahouse").

### 6. UI Color Palette

> Choose 7 hex colors for the terminal UI:
>
> | Key | Purpose | Example |
> |-----|---------|---------|
> | primary | Main accent color | `#8B7355` |
> | secondary | Secondary accent | `#6B4423` |
> | accent | Highlights, emphasis | `#CD853F` |
> | background | Terminal background | `#1a1a1a` |
> | surface | Panel/card background | `#2d2d2d` |
> | text | Primary text color | `#d4c5a9` |
> | border_style | Rich border style | `heavy` or `rounded` |

## Output: visual_style.yaml

```yaml
positive_suffix: >-
  {style description, under 40 tokens}

negative_prompt: >-
  {exclusions, under 45 tokens}

preferred_model: {sdxl|flux}

base_seed: 42

visual_tag_overrides:
  {location}: "{description, under 18 tokens}"
  {location}: "{description}"
```

Save to: `genre_packs/{slug}/visual_style.yaml`

## Output: theme.yaml

```yaml
primary: '{hex}'
secondary: '{hex}'
accent: '{hex}'
background: '{hex}'
surface: '{hex}'
text: '{hex}'
border_style: {heavy|rounded}
```

Save to: `genre_packs/{slug}/theme.yaml`

## SUCCESS CRITERIA

- Art direction is clear and genre-appropriate
- positive_suffix is under 40 tokens
- negative_prompt is under 45 tokens
- At least 8 location tag overrides defined
- UI colors are readable (sufficient contrast between text and background)
- visual_style.yaml and theme.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-audio" next="step-14-audio">
    Visual style locked in — continue to Audio
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust the visual style
  </case>
  <case value="back-to-prompts" next="step-12-prompts">
    Back — visual style changes my sense of the prompts
  </case>
</switch>
