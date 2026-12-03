# Design System — PersonalInterviewSimulator ("Your Interview Desk")

> **Design Variant:** Variant 3 — *Classic Editorial Rail with Integrated Composer Dock*
> **Source of truth:** [`style.css`](src/interview_simulator/static/style.css), [`index.html`](src/interview_simulator/static/index.html), [`report_view.py`](src/interview_simulator/report_view.py)
> **Scope:** Built-in FastAPI web UI (`src/interview_simulator/static/`) and report presentation (`report_view.py`). Does **not** apply to `InterviewWiki/`'s immutable `method-v1` resume template.

---

## 1. Visual Tone & Brand Personality

**Theme:** *Private Editorial Interview Desk* — a calm, focused, paper-and-slate workspace built for high-stakes interview preparation with local-first privacy transparency.

- **Atmosphere:** Quiet, structured, distraction-free, and trustworthy. Uses crisp hairline borders and subtle single-layer card elevation (`--shadow-card`) without decorative gradients or visual clutter.
- **Signature Visual Cues:**
  - Deep Charcoal Slate (`#36454F`) primary actions, active workflow step pill, and `4px` logical start (`border-inline-start`) accent bars on primary focus cards.
  - Crisp Paper White (`#FFFFFF`) elevated cards set against a Soft Cool Mist (`#F4F6F7`) canvas.
  - Steel Blue (`#3C6784`) high-visibility keyboard focus rings (`:focus-visible`).
  - Persistent privacy pill in the top bar (`#connection-summary`) and custom `/static/logo.png` emblem.
  - Native multilingual clarity for **English (`en`)**, **Japanese (`ja`)**, and **Traditional Chinese (`zh-Hant`)**.

---

## 2. Color Palette & Contrast

### Core Brand & Neutral Tokens

| Token | Hex / Value | Role & Usage | Contrast Reference |
| --- | --- | --- | --- |
| `--charcoal` | `#36454F` | Primary CTA fill, active sidebar step (`[aria-current="step"]`), privacy pill, `<progress>` fill, `4px` card left accent bar, links | `9.90:1` with `#FFFFFF` text (AAA) |
| `--charcoal-hover` | `#29353D` | Hover state for primary buttons and `#stop:not([hidden])` | `12.57:1` with `#FFFFFF` text (AAA) |
| `--ink` | `#26333C` | Primary body text, headings, secondary button text, form input text, active table headers | `12.95:1` on `#FFFFFF` / `11.95:1` on `#F4F6F7` (AAA) |
| `--muted` | `#566671` | Secondary copy, subtitles, metadata, inactive workflow steps, footer, `.composer-hint` | `5.94:1` on `#FFFFFF` / `5.48:1` on `#F4F6F7` (AA) |
| `--slate` | `#708090` | Available neutral slate token | `4.05:1` on `#FFFFFF` |
| `--paper` | `#FFFFFF` | Sticky header, sidebar rail, cards, inputs, report surface, modal dialog, button text on `--charcoal` | Surface base |
| `--canvas` | `#F4F6F7` | Main application background, `.setup-box`, `.card-footer`, `.composer-footer`, `.review-row`, secondary button hover | Surface base |
| `--surface-subtle` | `#EDF0F2` | Inline `<code>` fill, `.save-badge`, `.status-pill`, `<progress>` track | Subtle tint on `--paper` |
| `--line` | `#D3D3D3` | Structural dividers, header/sidebar/footer borders, card borders, table rules | `1.50:1` on `#FFFFFF` *(non-interactive dividers only)* |
| `--border-interactive` | `#6F7D87` | Borders on `<input>`, `<select>`, `<textarea>`, `button.secondary`, and `dialog:modal` | `4.23:1` on `#FFFFFF` / `3.91:1` on `#F4F6F7` *(meets WCAG 1.4.11 `>= 3:1`)* |
| `--border-interactive-hover` | `#566671` | Hover border on interactive inputs, selects, textareas, and secondary buttons | `5.94:1` on `#FFFFFF` (AA) |

### Semantic, State & Elevation Tokens

| Token | Value | Role & Usage | Contrast / Behavior |
| --- | --- | --- | --- |
| `--focus` | `#3C6784` | `:focus-visible` outline (`3px solid`, `outline-offset: 3px`; `6px` inside `.composer-body textarea`) | `6.06:1` on `#FFFFFF` / `5.59:1` on `#F4F6F7` (AA/AAA) |
| `--error` | `#9D2634` | Active error/warning states on `.status[data-state="error"]`, `.status-banner[data-state="error"]`, and `.recording-warning` (paired with `color-mix()` tinted background and `4px` `--error` logical start bar) | `7.61:1` on `#FFFFFF` (AAA) |
| `--shadow-card` | `0 1px 2px rgb(38 51 60 / 4%)` | Subtle single-layer elevation on `.card`, `.score-overview`, `.findings`, `.score-section`, `.report-document` | Soft editorial depth |
| `dialog::backdrop` | `rgb(38 51 60 / 45%)` | Native top-layer modal scrim with `overscroll-behavior: contain` | Modal overlay |

### Color & Accessibility Guarantees

- `color-scheme: light` is declared in `:root`.
- Interactive control borders (`--border-interactive: #6F7D87`) exceed WCAG 2.1 SC 1.4.11 (`>= 3:1`) against both `--paper` and `--canvas`, while `--line` (`#D3D3D3`) is reserved for decorative dividers and card boundaries.
- Status and error states (`.status[data-state="error"]`, `.status-banner[data-state="error"]`, `.recording-warning`) always pair `--error` text and borders with explicit text messages.
- `@media (forced-colors: active)` maps cards, dialogs, pills, and badges to `CanvasText`, `4px` accent bars to `Highlight`, active workflow steps to `Highlight` / `HighlightText`, and `<progress>` to `forced-color-adjust: auto`.

---

## 3. Typography

### Font Stack

```css
font-family: "DejaVu Sans", "Hiragino Sans", "Yu Gothic", "Microsoft JhengHei", "Noto Sans CJK TC", sans-serif;
```

- Clean humanist/neo-grotesque stack prioritized for Latin and CJK (`ja`, `zh-Hant`) legibility without external font CDNs.
- Inline `<code>` and `<pre>` inherit system monospace; numeric timers, counters, and score tables use `font-variant-numeric: tabular-nums`.

### Fluid `rem` + `clamp()` Type Scale

| Element / Role | CSS `font-size` | Weight | Line Height | Tracking / Behavior |
| --- | --- | --- | --- | --- |
| Score KPI (`.score-number`) | `clamp(2.5rem, 2rem + 2.5cqi, 3.5rem)` | `700` | `1.05` | `-0.03em`, `tabular-nums` |
| Page Title (`h1`) | `clamp(1.5rem, 1.2rem + 1.25vw, 2rem)` | `700` | `1.25` | `-0.025em`, `text-wrap: balance` |
| Active Question (`#question`) | `clamp(1.375rem, 1.15rem + 1vw, 1.75rem)` | `700` | `1.45` | `-0.02em`, `text-wrap: balance` |
| Report H1 (`.report-document h1`) | `1.625rem` *(standalone export)* | `700` | `1.25` | Embedded reports shift `h1..h4` to `h2..h5` |
| Section Heading (`h2`) | `clamp(1.125rem, 1.05rem + 0.35vw, 1.3125rem)` | `700` | `1.35` | `text-wrap: balance` |
| Brand Wordmark (`.wordmark`) | `1.25rem` *(mobile `1.125rem`)* | `700` | `1.2` | `-0.025em`; paired with `48×48` (`3rem`) `/static/logo.png` (`40×40` / `2.5rem` mobile) |
| Dialog Title (`.dialog-title`) | `1.25rem` | `700` | `1.25` | Modal heading (`#confirm-title`) |
| Subsection Heading (`h3`) | `1.0625rem` | `600` | `1.4` | `text-wrap: balance` |
| Body Copy (`body`, `p`) | `1rem` (`100%` root) | `400` | `1.65` | `max-inline-size: 72ch`, `text-wrap: pretty` |
| Labels / Buttons / Subtitles | `0.9375rem` | `600` labels/primary, `500` secondary | `1.35–1.45` | `min-block-size: 2.75rem` on controls |
| Nav / `.muted` / Table / `.review-row p` | `0.875rem` | `400–500` (`600` active step) | `1.5` | Clean compact hierarchy |
| Pills / Badges / Footer / Hints | `0.8125rem` *(mobile pill `0.75rem`)* | `400–600` | `1.3–1.5` | `.score-eyebrow` `0.75rem` uppercase (`0.06em`) |
| Inline Code (`code`) | `0.875em` | `400` | `1.4` | `overflow-wrap: anywhere` |

---

## 4. Radii, Cards, Composer Dock & Icon Strategy

### Border Radii & Surfaces

| Token / Component | Value | Styling Details |
| --- | --- | --- |
| `--radius-control` | `0.375rem` (`6px`) | Buttons, inputs, selects, workflow nav buttons, `.setup-box`, `.code-env`, `.code-terminal`, `.review-row`, `.status` |
| `--radius-card` | `0.5rem` (`8px`) | `.card`, `.score-overview`, `.findings`, `.score-section`, `.report-document` |
| `--radius-dialog` | `0.75rem` (`12px`) | `dialog:modal` with `overscroll-behavior: contain` |
| `--radius-pill` | `999px` | `.privacy-pill`, `.save-badge`, `.status-pill`, `<progress>` |

- **Primary Focus Cards (`.card-accent`, `.score-overview`, `.findings`):** `8px` (`0.5rem`) Paper White cards with `1px solid var(--line)` and a `4px solid var(--charcoal)` logical left accent bar (`border-inline-start`).
- **Docked Model Card (`.card-docked`):** Combines `.card-body` with an integrated `.card-footer` on `--canvas` (auto-hidden via `:not(:has(:not(:empty)))` when empty).
- **Integrated Composer Dock (`.composer-card`):** Unifies the interview answer workflow into one `8px` Paper White card:
  - `.composer-toolbar`: Voice controls (`#record`, `#extend-record`, `#stop`) + `.voice-meta` (`#recording-clock` and `.audio-privacy-hint`).
  - `#recording-warning`: Conditional `--error` warning strip between toolbar and editor.
  - `.composer-body`: Borderless `#answer` textarea (`min-block-size: 10rem`) with `#answer-label`.
  - `.composer-footer`: `--canvas` footer bar pairing `#answer-count` (`tabular-nums`) with `.composer-hint`.

### CSP-Safe Local Icon Strategy

The FastAPI app enforces a strict Content Security Policy in `security.py`:
`default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`

- **Zero external CDNs** (no Google Fonts, Material Symbols CDN, or Tailwind CDN) and **zero `data:` URLs** in CSS or HTML.
- **21 local SVG icons** under `/static/icons/*.svg` are bound in CSS `:root` custom properties (`--icon-lock`, `--icon-mic`, `--icon-arrow-right`, etc.) and rendered on `::before` / `::after` pseudo-elements using `mask-image`, `background-color: currentColor`, and `forced-color-adjust: none`.
- Using CSS pseudo-elements keeps button `.textContent` intact for `app.js` dynamic label updates and `i18n.js` TreeWalker translations.

---

## 5. Layout Architecture, CSS Layers & Responsive Rules

### CSS Cascade & Logical Properties

`style.css` organizes all rules into seven explicit cascade layers:
`@layer reset, tokens, base, layout, components, utilities, print;`

- Uses **CSS logical properties** throughout (`inline-size`, `block-size`, `margin-inline`, `padding-block`, `border-inline-start`, `border-block-end`, `inset-block-start`) for clean directional layout.
- Uses **viewport-locked `dvh` sizing on desktop**: `--header-height: 4.5rem` (`72px` desktop; `4rem` / `64px` on `<= 50rem` mobile) with tight-cropped transparent `/static/logo.png` (`48×48` / `3rem` desktop, `40×40` / `2.5rem` mobile). `body { block-size: 100dvh; overflow: hidden; display: flex; flex-direction: column; }` (with no `scrollbar-gutter: stable` on `html`) anchors a full-bleed `.workspace` (`inline-size: 100%`, `block-size: calc(100dvh - var(--header-height))`, `grid-template-columns: clamp(13rem, 16vw, 14.5rem) minmax(0, 1fr)`).
- **Edge-anchored rail & independent `.content-pane`**: `.workflow` sits flush against the viewport's left edge (`block-size: 100%`, `overflow-y: auto`, `overscroll-behavior: contain`), while `.content-pane` (`block-size: 100%`, `overflow-y: auto`, `overscroll-behavior: contain`, `display: flex; flex-direction: column`) wraps both `<main id="main-content">` (`flex: 1 0 auto`) and `<footer>` (`flex: none`). *Get Started* fits cleanly without a vertical scrollbar, and `goScreen()` resets `.content-pane` scroll to the top on screen transitions.
- Includes a keyboard **skip link** (`.skip-link` targeting `#main-content`), revealed on `:focus-visible`.

### Shell & 6-Step Responsive Flow

```mermaid
flowchart TD
  Header["Sticky Header (.app-header, --header-height: 4.5rem / 72px desktop, 4rem / 64px mobile) - 48x48 (40x40 mobile) /static/logo.png + InterviewSimulator | Persistent #36454F Privacy Pill"]
  Header --> Workspace["Full-Bleed Workspace (.workspace, inline-size: 100%, calc(100dvh - var(--header-height)))"]

  subgraph Desktop["Desktop (> 50rem / 800px): Edge-Anchored 2-Column Grid"]
    Rail["Flush-Left Workflow Rail (.workflow, clamp(13rem, 16vw, 14.5rem), block-size: 100%) - 6 Steps with #36454F Active Pill"]
    PaneD["Scrollable Content Pane (.content-pane, block-size: 100%) - main (.screen, max 52.5rem / 840px) + footer"]
    Rail --- PaneD
  end

  subgraph Mobile["Mobile (<= 50rem / 800px): Natural-Scroll Single Column"]
    Strip["Sticky Horizontal Stepper (.workflow, inset-block-start: var(--header-height)) - scroll-snap-type: x proximity"]
    PaneM["Content Pane (.content-pane) - main (.screen) + footer"]
    Strip --> PaneM
  end

  Workspace --> Desktop
  Workspace --> Mobile

  PaneD --> Steps["6-Step Interview Desk Flow: 1. Get started -> 2. Select Model -> 3. Select Job -> 4. Start Interview (Composer Dock) -> 5. Review Answers -> 6. Interview Report"]
```

### Breakpoints & Container Queries

| Scope | Condition | Behavior |
| --- | --- | --- |
| **Shell (`@media`)** | `max-width: 50rem` (`800px`) | `--header-height` narrows to `4rem` (`64px`), `.brand-logo` to `2.5rem` (`40px`), and `.wordmark` to `1.125rem`; `body` and `.workspace` restore natural page scroll (`block-size: auto`, `overflow: visible`); `.workspace` collapses from `clamp(13rem, 16vw, 14.5rem) minmax(0, 1fr)` to `1fr`; `.workflow` switches from flush-left vertical rail to sticky horizontal scrollable stepper (`inset-block-start: var(--header-actual-height, var(--header-height))`, `scroll-snap-type: x proximity`; `ResizeObserver` keeps `--header-actual-height` synced and `goScreen()` centers the active step on mobile while scrolling `.content-pane` on desktop); `.privacy-pill` stays visible in compact form. |
| **Touch (`@media`)** | `pointer: coarse` | Increases minimum tap target `min-block-size` on buttons, selects, and inputs from `2.75rem` (`44px`) to `3rem` (`48px`). |
| **Motion (`@media`)** | `prefers-reduced-motion: reduce` | Collapses animations/transitions to `0.01ms` and disables smooth scrolling. |
| **High Contrast (`@media`)** | `forced-colors: active` | Enforces `CanvasText` borders on cards, dialogs, pills, `.brief-pill`, and `.unverified-badge`, `Highlight` active rail/accent bars, and native `<progress>` contrast. |
| **Form Grids (`@container`)** | `inline-size >= 34rem` | `.field-grid-2` switches to 2 equal columns; `.task-model-controls` and `.task-model-meta` expand into multi-column grids inside `.details-body`. |
| **Review Rows (`@container`)** | `inline-size < 30rem` | `.review-row` stacks text above its `.review-row-actions` buttons inside `#review-list` / `#saved-runs`. |
| **Brief & Coach Grids (`@container`)** | `inline-size >= 38rem` | `.brief-grid` (Recruiter concerns + SWOT highlights), `.findings-grid`, and `.coach-grounding-grid` (Confirmed Profile Facts vs. Suggested Framing / Unverified Gaps) display side-by-side in 2 columns. |
| **Report Tables (`@container`)** | `inline-size >= 44rem` | `.score-grid` places *Topic scores* and *Rubric dimensions* side-by-side; `.table-wrapper` provides keyboard-focusable horizontal scroll (`tabindex="0"`, `role="region"`). |
| **Standalone Export (`body.export-body`)** | `body.export-body, body:has(> .export-report)` | Unlocks desktop viewport scroll (`block-size: auto; min-block-size: 100dvh; overflow: visible; display: block;`) so downloaded standalone HTML reports (`standalone_html()`) scroll cleanly on desktop viewports. |
| **Print (`@media print`)** | Print / PDF export | Resets `html, body, .workspace, .content-pane, main` to `block-size: auto !important; overflow: visible !important; display: block !important;` so multi-page reports never clip; hides `.skip-link`, `.app-header`, `.workflow`, `footer`, `.actions`, `.status`, `.coach-panel`, and `.report-history`; prints `#report-screen` in 2-column `.findings-grid` / `.score-grid` with `break-inside: avoid` and `print-color-adjust: exact` on `<progress>`. |

---

## 6. Key Screens & Functional States

1. **Get Started (`connection-screen`):** Left-accented card with UI locale selector (`en`, `ja`, `zh-Hant`), overview, local-audio privacy note, and primary CTA (`Continue to Select Model`).
2. **Select Model (`models-screen`):** Left-accented provider setup card (`local`, `google`, `openai`, `anthropic`, `ollama`) with dynamic `#local-help` runtime detection (auto-probing configured URL, `:8080`, and `:8081` on Step 2 load to display live GGUF filename/endpoint/context or offline `.env`/`.code-terminal` setup), docked model picker card (`.card-docked`), collapsible `<details id="advanced-models">` for per-task overrides and call budget, and distinct unmasked `#provider-status` / `#settings-status` error banners.
3. **Select Job Interview (`job-screen`):** Prepared job opportunity selector with past run count, 2-column language/flow grid (`.field-grid-2`), `#practice-mode` selector (`Exam` vs. `Coached rehearsal`), left-accented `#role-brief` (**Role strategy & readiness brief** card showing `#role-brief-progress` longitudinal trend, `#role-brief-pills` requirement match/partial/gap/unknown badges, `#role-brief-claims` confirmation count, 2-column `.brief-grid` for `#role-brief-concerns` & `#role-brief-swot`, and `#pre-coach-btn` launching inline `#pre-coach-panel`), left-accented `.readiness` card (voice status, data disclosure, conditional cloud consent), and Start / Resume actions.
4. **Start Interview (`interview-screen`):** Progress header (`Question N of 10`, friendly `Company — Role` `#run-label`, `#save-state` pill, `#ceremony` button, `<progress>` bar), left-accented `.question-card` (`h1#question` + `#play`), integrated `.composer-card` dock (voice controls, `#recording-clock`, `#recording-warning`, `#answer` textarea at `10rem` min height, `#answer-count` + 6,000-char/3-min hint), navigation/submit bar, inline `#answer-review` card (Step 5, with per-row **Ask Coach to Review Draft** button rendering grounded `.coach-inline-feedback` before locking answers), and session utility bar.
5. **Interview Report (`report-screen`):** Header with `#report-progress` status pill, export toolbar (Stop/Resume, `#grant-calls` **Grant +12 calls & resume** shown when `CALL_BUDGET` pauses a draft report, Download Markdown/HTML, Print, Practice again), `.report-overview` (left-accented `.score-overview` KPI card, 2-up `.findings-grid`, 2-up `.score-grid` with `.table-wrapper` and visually hidden `<thead>` column headers), sanitized `.report-document` (headings shifted to `h2..h5` when embedded; `h1` preserved in `standalone_html()`), left-accented `#coach-panel` (**Career-coach debrief**, hidden in `@media print`, featuring `#coach-status`, quick-action buttons `#coach-quick-lowest`/`#coach-quick-skipped`/`#coach-quick-concerns`, `#coach-transcript` with side-by-side `.coach-grounding-grid` Confirmed Profile Facts vs. Suggested Framing & `.unverified-badge` `unverified-in-personalwiki`, `#coach-input`/`#coach-send`/`#coach-stop`, and `#action-plan-list` persisted via `PATCH /api/coaching/action-items/{item_id}`), and `.report-history` saved interviews list.
6. **Confirmation Modal (`dialog#confirm-dialog`):** Native `<dialog>` with `#confirm-title`, `#confirm-message`, and `<form method="dialog">` actions (`#confirm-cancel` with `autofocus` and `#confirm-proceed`).

---

## 7. Career-Coach Component Grammar (Variant 3 Additions)

- **Requirement & Confirmation Pills (`.brief-pill`, `#role-brief-claims`):** Pill chips (`--radius-pill`, `tabular-nums`) mapping `data-kind="match"` to solid `--charcoal` / `#FFFFFF` and `data-kind="gap"` to `--error` tinted borders so strategic role gaps stand out without relying on color alone.
- **Confirmed-vs-Framing Dual Columns (`.coach-grounding-grid`, `.coach-grounding-col`):** Renders verified candidate evidence (`fact_ids`) and company research (`source_ids`) alongside suggested framing and unverified items inside Paper White columns on `--canvas` `.coach-turn` cards; any claim or number missing from Snapshot v2 receives `.unverified-badge` (`unverified-in-personalwiki`, `--error` tinted pill).
- **CSP-Safe Zero-Inline-Style Rule:** Because `security.py` enforces `style-src 'self'` without `'unsafe-inline'`, all Career-Coach panels (`#role-brief`, `#pre-coach-panel`, `.coach-inline-feedback`, `#coach-panel`, `#action-plan-list`, `#grant-calls`) toggle visibility solely via the HTML `hidden` attribute and semantic `data-*` / CSS classes—never inline `style="..."` attributes.
