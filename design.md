# LLM Hallucination Comparison — Cohere-Inspired Design System

## Overview

Cohere's current web presence feels like a sober enterprise AI command center with editorial restraint. The experience opens on a monumental typographic declaration over a white canvas, then uses abstract media, dark product mockups, trust signals, and generous empty space to make AI infrastructure feel controlled rather than speculative.

Product surfaces use deep green or dark navy bands. Blog and research surfaces use publishing-system clarity: large filters, thin rules, dense lists, and pale technical backgrounds.

The distinctive combination is austere black-and-white UI interrupted by tactile brand imagery and editorial color. The system avoids decorative chrome. Color arrives through coral taxonomy chips, blue editorial links, pale green or blue technical backgrounds, and dark product environments.

### Key characteristics

- Monumental display headlines with tight line height and negative tracking
- White editorial canvases interrupted by deep green or dark navy bands
- Rounded media and product cards
- Pill-shaped primary actions
- Monochrome trust and status treatments
- Agent-console mockups with compact status chips
- Rule-separated research lists and prominent filters
- Restrained surfaces with depth from contrast and thin borders

## Project adaptation

This design system will be adapted into a professional glass-morphism research console without losing the source reference's editorial restraint.

- Use a pale stone and white canvas with subtle blue and green ambient fields.
- Use translucent glass panels for setup, live status, summaries, and result controls.
- Keep content surfaces mostly flat and readable.
- Use the dark navy and enterprise green colors for visual anchors and media-like panels.
- Use coral for taxonomy and selected states.
- Use action blue for links and informational emphasis.
- Use the supplied comparison illustration in the hero, with a clear note that its labels and metric values are illustrative rather than live results.
- Use grid lines, particle fields, and provider-status details as supporting technical elements.
- Avoid excessive blur, decorative gradients, and oversized animation.
- Keep all scientific labels, metrics, errors, and model identifiers visually explicit.

## Colors

### Brand and accent

| Token | Value | Use |
|---|---|---|
| Cohere Black | `#000000` | Highest-contrast text and announcement areas |
| Near Black | `#17171C` | Primary CTAs and dark controls |
| Enterprise Green | `#003C33` | Dark product bands and model environment panels |
| Dark Navy | `#071829` | Security, technical, and data-analysis bands |
| Action Blue | `#1863DC` | Links, pagination, informational emphasis |
| Focus Blue | `#4C6EE6` | Keyboard focus rings |
| Focus Violet | `#9B60AA` | Text-input focus |
| Coral | `#FF7759` | Taxonomy and warm selection accents |
| Soft Coral | `#FFAD9B` | Pale taxonomy borders |
| Error Red | `#B30000` | Validation and error emphasis |

### Surface

| Token | Value | Use |
|---|---|---|
| Canvas | `#FFFFFF` | Default page and card surface |
| Soft Stone | `#EEECE7` | Neutral technical surfaces |
| Pale Green | `#EDFCE9` | Model and research context panels |
| Pale Blue | `#F1F5FF` | Informational and result surfaces |
| Card Border | `#F2F2F2` | Soft containment lines |
| Hairline | `#D9D9DD` | Dividers and standard borders |
| Border Light | `#E5E7EB` | Secondary rules |

### Text

- Ink: `#212121`
- Muted Slate: `#93939F`
- Slate: `#75758A`
- Success Green: `#2E6A52`
- Glass White: `rgba(255, 255, 255, 0.72)`

### Glass treatment

Use translucent white or pale technical surfaces with:

- `backdrop-filter: blur(18px)`
- `-webkit-backdrop-filter: blur(18px)`
- 1px translucent border
- Minimal diffuse shadow
- No decorative shadow on ordinary text or tables

Example:

```css
.glass-panel {
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(18px);
  border: 1px solid rgba(255, 255, 255, 0.82);
  box-shadow: 0 16px 48px rgba(7, 24, 41, 0.08);
}
```

## Typography

### Font families

- Display: `CohereText`, then `Space Grotesk`, `Inter`, `ui-sans-serif`, `system-ui`
- Body/UI: `Unica77 Cohere Web`, then `Inter`, `Arial`, `ui-sans-serif`, `system-ui`
- Technical: `CohereMono`, then `JetBrains Mono`, `SFMono-Regular`, `Consolas`, monospace

The exact proprietary fonts may not be bundled. Use open fallbacks without changing the type hierarchy.

### Hierarchy

| Role | Size | Weight | Line height | Letter spacing |
|---|---:|---:|---:|---:|
| Hero display | 96px | 400 | 1.00 | -1.92px |
| Product display | 72px | 400 | 1.00 | -1.44px |
| Section display | 60px | 400 | 1.00 | -1.20px |
| Section heading | 48px | 400 | 1.20 | -0.48px |
| Card heading | 32px | 400 | 1.20 | -0.32px |
| Feature heading | 24px | 400 | 1.30 | 0 |
| Body large | 18px | 400 | 1.40 | 0 |
| Body | 16px | 400 | 1.50 | 0 |
| Button | 14px | 500 | 1.71 | 0 |
| Caption | 14px | 400 | 1.40 | 0 |
| Technical label | 12px | 500 | 1.40 | 0.28px |

### Principles

- Use massive type sparingly.
- Keep display type tight.
- Prefer size and surface contrast over heavy bold weight.
- Use uppercase monospace labels for system and provider metadata.
- Use coral only for taxonomy and warm accent details.
- Do not turn blue or green into generic decorative broad page fills.

## Layout

### Spacing

Use an 8px base system with 4px, 12px, 16px, 20px, 24px, 28px, 32px, 40px, 56px, 64px, and 80px as common increments.

Use generous section spacing. Dense content is reserved for datasets, model tables, provider logs, and result rows.

### Navigation

- Three zones: project identity on the left, research sections in the center, and primary action on the right
- Sections: Overview, Experiment, Results, Dataset, Methodology
- Desktop navigation remains visible
- Mobile navigation collapses to a compact menu
- Add a small environmental status indicator, for example “LOCAL + FREE ROUTES”

### Main dashboard

1. A compact announcement/status band.
2. A large editorial hero with the supplied model-comparison illustration and a clear illustrative-data disclaimer.
3. Four summary metrics.
4. A two-column experiment workspace:
   - model and provider selection
   - prompt variants and run controls
5. A dark technical band containing aggregate metrics and result visualization.
6. A rule-separated dataset and methodology section.
7. A final dark navy or enterprise-green footer.

### Container

- Maximum content width: 1440px
- Desktop gutters: 48px
- Tablet gutters: 24px
- Mobile gutters: 16px

## Elevation and creative elements

Cohere is mostly flat; depth should come from surface alternation and thin borders rather than decorative shadows.

Use the following project-specific creative elements:

- **Ambient field:** pale green and pale blue radial fields behind the hero
- **Comparison illustration:** hero media with an explicit note that embedded model labels and percentages are not current routes or results
- **Particle grid:** understated technical dots or a 24px grid inside dark result panels
- **Data prism:** an abstract translucent panel behind aggregate metrics
- **Provider chips:** compact coral or blue status chips with exact model IDs
- **Terminal trace:** monospace request and result metadata
- **Claim cards:** small supported, omitted, contradicted, unsupported, and review states
- **Connected bands:** a rule-separated section transition instead of separate playful cards

Use creative elements only when they communicate status or scientific information.

## Shapes

| Token | Value | Use |
|---|---:|---|
| xs | 4px | Thumbnails and utility elements |
| sm | 8px | Cards, chips, and dialogs |
| md | 16px | Glass panels |
| lg | 22px | Media and model-visualization cards |
| xl | 30px | Research filters |
| pill | 32px | Primary CTAs |
| full | 9999px | Status dots and round controls |

Primary controls use pill shapes. Standard forms use rectangular 8px fields. Research cards use 16px radius or 1px rule-separated layouts.

## Components

### Primary button

- Near-black or dark green
- 14px-16px body text
- 12px 24px padding
- 32px pill radius
- Action blue focus ring

### Secondary button

- Text or underlined action
- Transparent background
- No broad filled surface
- Used for exports and supporting actions

### Glass setup panel

- 16px radius
- Translucent white background
- 18px blur
- Thin border
- Model cards inside with exact provider and model ID

### Model card

- Family name in technical uppercase
- Display name
- Exact model ID in monospace
- Provider and route type
- Free-tier or current free-route status
- Selection state in near-black or coral
- Search/filter on family, display name, and exact model ID
- OpenRouter list sourced from the live catalog and restricted to zero-price text-input/text-output models
- Embedding-only and decision-only endpoints excluded from factual answer comparisons

### Agent-console visual

- Deep navy or near-black panel
- White and muted text
- Status dots
- Prompt, provider, and generation settings
- A coral or blue accent for active states

### Summary metric

- Large editorial number
- 11px-12px uppercase technical label
- One thin rule below or beside the metric
- No nested card decoration

### Claim taxonomy

- Supported: pale green
- Contradicted: coral or red
- Unsupported: soft coral
- Omitted: pale blue
- Human-reviewed: near-black

### Research table

- Rule-separated rows
- Exact model IDs
- Prompt version
- Repetition
- Status
- Accuracy
- Answer or failure text
- Horizontal overflow contained on mobile

### Dataset list

- Rule-separated
- Question number on the left
- Question and trusted reference on the right
- Coral or blue accent only on active rows

### Footer

- Deep enterprise green or dark navy
- White headline
- Muted legal and methodology text
- Technical model/project label

## Interaction states

| State | Treatment |
|---|---|
| Default | 1px hairline border |
| Hover | Blue, coral, or near-black one-state emphasis |
| Selected | 2px near-black border and pale green surface |
| Focus | 2px action-blue or violet ring |
| Running | Animated dark panel status and non-blinking text |
| Success | Pale green chip and textual success label |
| Error | Red border, error text, and provider HTTP context |
| Blocked | Stone surface with explicit setup requirement |

## Accessibility

- Minimum 4.5:1 text contrast
- Visible keyboard focus
- Labels for every control
- Status text alongside every color
- Respect `prefers-reduced-motion`
- Do not animate essential scientific states
- Touch targets at least 44px high
- Tables remain keyboard-scrollable

## Responsive behavior

| Width | Layout |
|---|---|
| <425px | Single column, compact navigation, stacked model cards |
| 425-640px | One-column hero and setup, stacked metrics |
| 640-768px | Wider single column and stacked two-card sections |
| 768-1024px | Two-column model grid, condensed navigation |
| 1024-1440px | Full navigation, split setup workspace |
| 1440px+ | 1440px centered container and generous vertical spacing |

### Collapse strategy

- Navigation becomes a compact menu.
- Model cards become full-width.
- Metrics become two columns and then one.
- Experiment setup stacks below the model visualization.
- Dataset and research rows stack metadata under titles.
- Results tables scroll horizontally instead of losing columns.

## Research integrity in the interface

- Always show exact model IDs.
- Separate provider from model family.
- Clearly mark provider, free-route status, and unavailable catalog state.
- Display failed requests and missing answers.
- Never present proxy scores as validated hallucination rates.
- Keep accuracy, omission, and hallucination metrics explicitly unscored until claim-level review has classified generated claims against evidence.
- Label unsupported, contradicted, omitted, and supported claims independently.
- Show prompt version and repetition for every answer.
- Display timestamps and provider request status.
- Disable paid fallbacks by default.
- Never hide quota exhaustion or billing errors.

## Implementation defaults

- React + TypeScript-compatible JSX
- Vite build
- FastAPI API
- SQLite persistence
- OpenRouter and Gemini calls only from the backend
- Backend environment variables for API keys
- 30 factual questions
- 1-5 repetitions
- Three controlled prompt variants
- Human-review fields for claim-level review
- CSV and JSON exports

## Known gaps

- Proprietary Cohere font files are not part of this project.
- Public Cohere visual examples do not validate every dashboard interaction.
- Glass blur should remain subtle to preserve table readability.
- Provider availability and free quotas can change and must be checked at runtime.
