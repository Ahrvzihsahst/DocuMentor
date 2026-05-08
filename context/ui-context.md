# UI Context

The full design system — every token, component pattern,
motion rule, and accessibility requirement — lives in
`context/design.md`. This file is the agent's working summary.
Read `context/design.md` when implementing a new component or
making any visual decision not covered here.

## Theme

Both light and dark modes ship in v0.1 with three states:
`system` (default), `light`, `dark`. Light mode is the
default for first-time visitors (legal/finance work skews
to light during business hours). The PDF viewer always
renders pages on a near-white canvas in both modes —
pages were designed for paper.

The visual language is **a trusted regulatory tool**,
sitting on the axis between Stripe Dashboard and a modern
legal research platform — closer to Stripe. Three
principles:

1. **Trust through restraint** — every visual element
   justifies its existence. No gradients on buttons, no
   glassmorphism, no animated AI sparkle effects.
2. **The document is the hero** — chrome recedes; the
   PDF and the cited answer are always the brightest,
   highest-contrast elements on screen.
3. **Density without clutter** — information per pixel,
   not whitespace per pixel. Body text is 14px (Linear,
   Notion, Stripe Dashboard density), not 16px.

What this product does **not** ship: purple gradients,
glassmorphism, neon accents, emoji-heavy UI, AI shimmer
effects, "thinking" sparkles, oversized hero text inside
the app, decorative drop shadows on cards, rainbow syntax
highlighting. See `context/design.md` §1.3 for the full list.

Implementation: `next-themes` with the `class` strategy,
preference mirrored to `users.theme_preference` so it
follows the user across devices. Inline `<script>` in
`<head>` sets the class before paint to avoid FOUC.

## Colors

All colors are CSS custom properties wired through the
Tailwind v4 `@theme` block in
`apps/web/app/globals.css`. Never use a raw hex value.
Never use `bg-[#...]` arbitrary Tailwind escapes.

Primary accent is **`#2C5282`** (light mode) /
**`#5B8BC4`** (dark mode) — a custom muted slate-blue
chosen for the gravitas of legal blue without corporate
dullness. Indian regulatory and judicial websites
(Income Tax portal, Supreme Court, RBI) trend toward
this band.

Key tokens (see `context/design.md` §3 for the full table):

| Token                       | Light      | Dark       | Use                                  |
| --------------------------- | ---------- | ---------- | ------------------------------------ |
| `--color-bg`                | `#FFFFFF`  | `#0C0A09`  | App background                       |
| `--color-bg-subtle`         | `#FAFAF9`  | `#1C1917`  | Sidebar, chat input bg               |
| `--color-bg-muted`          | `#F5F5F4`  | `#292524`  | Card bg, hover states                |
| `--color-fg`                | `#1C1917`  | `#FAFAF9`  | Primary text                         |
| `--color-fg-muted`          | `#57534E`  | `#A8A29E`  | Secondary text                       |
| `--color-accent`            | `#2C5282`  | `#5B8BC4`  | Brand, primary buttons, focus ring   |
| `--color-accent-subtle`     | `#EBF1F8`  | `#1A2A3F`  | Selected state, citation pill bg     |
| `--color-success`           | `#15803D`  | `#4ADE80`  | "Ready" status                       |
| `--color-warning`           | `#A16207`  | `#FBBF24`  | Quota warning, low confidence        |
| `--color-danger`            | `#B91C1C`  | `#F87171`  | Errors, destructive, "not found"    |
| `--color-citation-highlight`| `#FEF08A`  | `#FACC15`  | PDF span highlight on citation click |

Color usage rules:

- 80/15/5: 80% neutrals, 15% borders/subtle states, 5%
  accent. The accent feels earned.
- Accent is for primary CTAs, links, focus rings,
  citation pills, streaming cursor, active nav indicator.
  Never for body text.
- Status colors are reserved for status. Use accent for
  a "Save" button, not success-green.
- Never combine warning + danger in the same view.
- All interactive elements pass WCAG AA (4.5:1 body,
  3:1 large), verified by `axe-core` in CI.

## Typography

| Role          | Font                        | Variable             |
| ------------- | --------------------------- | -------------------- |
| UI text       | Geist                       | `--font-sans`        |
| Code/mono     | Geist Mono                  | `--font-mono`        |
| Devanagari    | Noto Sans Devanagari (v0.2) | `--font-devanagari`  |

Loaded via `next/font/google` with `display: swap`. Geist
does not include Devanagari glyphs; Hindi support is
deferred to v0.2 but tokens and CSS classes are defined
now to avoid a refactor.

Type scale (modular, ratio 1.200):

| Token             | Size / line-height | Weight | Use                                    |
| ----------------- | ------------------ | ------ | -------------------------------------- |
| `--text-xs`       | 12 / 16            | 500    | Timestamps, badges, table meta         |
| `--text-sm`       | 13 / 18            | 400    | Sidebar, button text, secondary labels |
| `--text-base`     | 14 / 20            | 400    | **Default body** — chat, lists         |
| `--text-md`       | 15 / 22            | 400    | PDF text overlays, modal body          |
| `--text-lg`       | 16 / 24            | 500    | Section labels, modal titles           |
| `--text-xl`       | 18 / 26            | 500    | App page titles                        |
| `--text-2xl`      | 22 / 30            | 600    | Empty-state headlines, settings H1     |
| `--text-3xl`      | 28 / 36            | 600    | Marketing only                         |
| `--text-display`  | 40 / 48            | 600    | Marketing hero only                    |

Weights: 400 body, 500 labels, 600 headings. **No 700
inside the app** — only marketing display type.

Numerics: `font-feature-settings: "tnum" 1, "ss01" 1`
on every numeric display (token counts, dates, citation
page numbers, quota widget). Dates render as
`DD MMM YYYY` (e.g. `14 May 2026`) — unambiguous for
Indian users.

Markdown rendering for chat answers uses `react-markdown`
+ `remark-gfm` + `rehype-sanitize`. Inline `code` uses
`--font-mono`, 12.5px, `--color-bg-muted` background.
Headings inside answers max out at h3.

## Border Radius

Four values only — `4`, `6`, `8`, `12`. Nothing else.
**Never** more than `12px` (rounded-3xl reads as
consumer).

| Context                          | Radius |
| -------------------------------- | ------ |
| Inputs, small controls           | 4px    |
| Buttons, citation pills          | 6px    |
| Cards, modals, message bubbles   | 8px    |
| PDF viewer panel chrome          | 12px   |

## Spacing

4px base scale. Use tokens, never arbitrary px.

| Token         | px  | Use                                |
| ------------- | --- | ---------------------------------- |
| `--space-1`   | 4   | Tight icon gap, badge padding      |
| `--space-2`   | 8   | Inline gap, button inner padding   |
| `--space-3`   | 12  | Form field gap, list item padding  |
| `--space-4`   | 16  | Section gap inside card            |
| `--space-5`   | 20  | Page section gap                   |
| `--space-6`   | 24  | Major section gap                  |
| `--space-8`   | 32  | Top-level page padding             |
| `--space-12`  | 48  | Empty-state vertical rhythm        |

## Component Library

Tailwind CSS v4 + Radix UI primitives via shadcn/ui,
customized to match this token system. shadcn primitives
live in `apps/web/components/ui/` and are protected (see
`ai-workflow-rules.md`). Customization happens via
`components.json` and the Tailwind tokens, not by
editing primitives in place. shadcn's default radius
scale, palette, and Input/Button heights are overridden
to match this file.

Vercel AI Elements (`ai-elements/`) provides chat
streaming, sources, and reasoning components, also
customized to match the token system.

Other locked choices:

- Theme switching: `next-themes`
- Markdown: `react-markdown` + `remark-gfm` +
  `rehype-sanitize`
- Code highlighting: `shiki` with `vesper` theme
  (single theme, both modes)
- Motion: `framer-motion`
- PDF rendering: `react-pdf` (pdf.js wrapper)
- Resizable panes: `react-resizable-panels`
- Toasts: `sonner`
- Forms: `react-hook-form` + `zod`

## Layout Patterns

The chat view is a three-pane shell:

- **Top bar** (52px) — Logo, workspace switcher, search,
  avatar
- **Left pane** (280px, resizable 220–360px) — document
  list, tags, quota widget. Persisted to `localStorage`.
  Collapses to a slide-over below 1024px viewport.
- **Center pane** (flex-1, min 480px) — conversation
  messages, streaming cursor, sticky composer at bottom
- **Right pane** (`minmax(420px, 560px)`, collapsible to
  a 48px icon rail) — PDF viewer with citation
  highlighting

Implemented via CSS Grid:
`grid-template-columns: 280px 1fr minmax(420px, 560px);`
plus `react-resizable-panels`.

Below 768px viewport: single-pane tabbed layout
(Chat / PDF / Docs as bottom tabs). Mobile is a v0.2
polish target — v0.1 ships responsive but desktop-first.

Other layout rules:

- Borders over shadows. 1px `--color-border` to delineate
  surfaces. Shadows only for dropdowns (`shadow-sm`),
  modals (`shadow-md`), and the composer when scrolled.
- No card-on-card stacking. Flat hierarchy with borders.

Component-specific patterns (assistant message, user
message, composer, document list, PDF viewer, quota
widget, buttons, form fields, modals, empty states) are
specified in `context/design.md` §7.

## Icons

**Lucide React only.** No Material Icons, no custom SVG,
no icon mixing. `stroke-width: 1.75` is the project
default — Lucide's default 2 reads heavy next to Geist.

Sizes:

| Context                                | Size | Stroke |
| -------------------------------------- | ---- | ------ |
| Inline with `--text-sm`                | 14   | 1.75   |
| Default UI (buttons, sidebar, top bar) | 16   | 1.75   |
| Large UI (empty states, modal headers) | 20   | 1.75   |
| Hero / illustrative                    | 24+  | 1.5    |

The locked icon vocabulary is in `context/design.md` §6.3.
Two icons are explicitly **forbidden**:

- `Sparkles` — overused as "AI"; we don't decorate AI
  features with sparkles.
- `Bot` / `Cpu` for assistant avatar — assistant
  messages have no avatar circle, just a small text
  label.

Color rules: default `currentColor` (inherits text);
active `--color-accent`; destructive `--color-danger`;
status icons keep their semantic color. Never gradients.

## Streaming UX

The streaming experience is a design contract, not an
afterthought:

1. First token must arrive in ≤ 1.5 sec p95. The
   streaming text *is* the loading state — no skeleton.
2. If retrieval takes > 800 ms, a single inline status
   appears above the assistant label
   (*"Searching 23 pages…"* → *"Drafting answer…"*).
   Never "Thinking…", never a spinner with sparkles.
3. Citation pills appear **after** the message finishes
   streaming, all at once with a 120ms fade-in. This
   reads as "checked and verified."
4. The streaming caret is a 2px vertical bar in
   `--color-accent`, blinking at 1Hz, sitting at the
   cursor position. No "typing dots."
5. Stop button replaces send during stream, in
   `--color-danger` outline. Stopping mid-stream keeps
   the partial response with a small italic note:
   *"Response stopped."*

Full streaming spec: `context/design.md` §9.

## Motion

Motion serves comprehension, not delight. Every animation
respects `prefers-reduced-motion: reduce` — no
exceptions. Hover transitions are 120ms ease-out on
color only — no scale, no glow. No page transitions
(instant). No theme transition (instant — fades cause
flash-of-wrong-text). Full motion spec: `context/design.md` §8.

## Accessibility

WCAG 2.2 AA mandatory, AAA where possible. `axe-core`
runs in CI (Playwright + `@axe-core/playwright`); zero
violations on every page. Lighthouse Accessibility ≥ 95
on the chat page.

Non-negotiables:

- Color contrast: text ≥ 4.5:1, large ≥ 3:1, UI ≥ 3:1
- Keyboard-first: every interactive element reachable
  via Tab; focus ring (2px `--color-accent` with 2px
  offset) always visible
- Semantic HTML; no clickable `<div>`s
- `aria-live="polite"` on streaming message container;
  announce after stream completes (not per token)
- Modal focus trap + return focus to trigger on close
- Citation pills are `<button>` with descriptive
  `aria-label` ("Citation: page 23 of [doc]. Opens
  source in viewer.")

Full a11y spec: `context/design.md` §10.

## Design Review Checklist

Every PR with UI changes must satisfy the checklist in
`context/design.md` §14, including:

- Renders correctly in both light and dark modes
- All text passes WCAG AA (`axe-core` clean)
- Spacing, colors, font sizes use scale tokens, not
  arbitrary values
- Border radius is one of 4, 6, 8, 12
- No new icons outside the locked Lucide vocabulary
- Animations respect `prefers-reduced-motion`
- No purple gradients, glassmorphism, sparkles, or
  "AI shimmer"
