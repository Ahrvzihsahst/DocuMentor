# DocuMentor — Design System Specification

**Project**: DocuMentor — AI-powered document Q&A SaaS
**Version**: 0.1 (Pre-MVP)
**Owner**: Biswajit
**Last updated**: 2026-05-06
**Status**: 🟢 Locked for v0.1 build
**Companion to**: `context/spec.md`

---

## 1. Design Philosophy

### 1.1 The audience constraint
DocuMentor's users are **chartered accountants, company secretaries, and lawyers in India**. This audience is allergic to anything that looks playful, "AI-flashy," or like a consumer toy. They equate visual restraint with professional competence — the same instinct that makes them prefer Bloomberg Terminal over Robinhood.

The interface needs to read as: **a trusted regulatory tool**, on the visual axis between Stripe Dashboard and a modern legal research platform like Manupatra or SCC Online — closer to Stripe.

### 1.2 The three design principles
1. **Trust through restraint** — every visual element must justify its existence. No gradients on buttons, no glassmorphism, no animated AI sparkle effects. Calm > clever.
2. **The document is the hero** — chrome recedes; the PDF and the cited answer are always the brightest, highest-contrast elements on screen.
3. **Density without clutter** — professional users want information per pixel, not whitespace per pixel. We borrow Notion/Linear's information density, not consumer SaaS's airiness.

### 1.3 What we are NOT
| Avoid | Why |
|---|---|
| Purple gradients, glassmorphism, neon accents | Reads as consumer/B2C; erodes trust |
| Emoji-heavy UI, cute illustrations, playful microcopy | Wrong register for legal/finance |
| Animated AI shimmer, floating particles, "thinking" sparkles | Distracting; signals novelty product, not infrastructure |
| Excessive whitespace, oversized hero text on internal pages | Wastes screen real estate professionals paid for |
| Rainbow syntax highlighting, decorative borders, drop shadows on cards | Visual noise; legal/finance reads it as "amateur" |
| Marketing-style cards inside the app | Internal app ≠ landing page |

---

## 2. Theme Architecture

### 2.1 Mode
**Both light and dark, with three states**: `system` (default), `light`, `dark`.
- Persisted in `localStorage` AND mirrored to the `users.theme_preference` column so it follows the user across devices.
- Implemented via `next-themes` with `class` strategy (Tailwind `dark:` variants).
- No FOUC: `suppressHydrationWarning` on `<html>` + inline `<script>` in `<head>` to set the class before paint.
- Charts, PDF viewer background, and Langfuse trace embeds all listen to the theme via a single React context.

### 2.2 Mode-specific decisions
- **Light mode is the default** for first-time visitors (legal/finance still skews to light during work hours).
- **PDF viewer always renders on a near-white canvas**, even in dark mode — pages were designed for paper. Dark mode wraps the viewer chrome in dark, but the page itself stays light. This matches Adobe Acrobat, Preview, and is what the audience expects.
- **Code blocks** (rare in this product, but possible for citation snippets that contain XML/JSON) use a single low-contrast theme that works in both modes — `vesper` or `vitesse-light/dark` from Shiki, never rainbow themes.

---

## 3. Color System

### 3.1 Primary accent rationale
After weighing the three candidates against the audience:
- **Calm legal blue (#1E40AF, IBM-ish)** — too corporate, almost dated; reads as "old enterprise software."
- **Professional teal (#0F766E, Stripe/Linear-ish)** — modern but slightly fintech-startup; the Indian legal community doesn't respond to teal as a "serious" color the way fintech does.
- **Deep indigo (#3730A3)** — too rich; competes with content for attention.

**Choice: a custom muted slate-blue, `#2C5282`** — close to *Notion's* accent but slightly cooler, with the gravitas of legal blue and none of the corporate-software dullness. Indian regulatory and judicial websites (Income Tax portal, Supreme Court, RBI) trend toward this exact band of blue, which gives our users an unconscious "this belongs in my workflow" cue.

### 3.2 Token table (light mode)

| Token | Hex | Where it's used |
|---|---|---|
| `--color-bg` | `#FFFFFF` | App background |
| `--color-bg-subtle` | `#FAFAF9` | Sidebar, chat input bg |
| `--color-bg-muted` | `#F5F5F4` | Card backgrounds, hover states |
| `--color-bg-emphasis` | `#E7E5E4` | Active row, selected document |
| `--color-border` | `#E7E5E4` | Default borders, dividers |
| `--color-border-strong` | `#D6D3D1` | Input borders, focused borders |
| `--color-fg` | `#1C1917` | Primary text (warm near-black, not pure black) |
| `--color-fg-muted` | `#57534E` | Secondary text, labels |
| `--color-fg-subtle` | `#78716C` | Tertiary text, timestamps |
| `--color-accent` | `#2C5282` | Brand, primary buttons, links, focus ring |
| `--color-accent-hover` | `#1E3A5F` | Hover on primary actions |
| `--color-accent-subtle` | `#EBF1F8` | Selected state bg, citation pill bg |
| `--color-accent-fg` | `#FFFFFF` | Text on accent buttons |
| `--color-success` | `#15803D` | "Ingested", "Ready" status |
| `--color-success-subtle` | `#ECFDF5` | Success banner bg |
| `--color-warning` | `#A16207` | Quota warning, low confidence |
| `--color-warning-subtle` | `#FEFCE8` | Warning banner bg |
| `--color-danger` | `#B91C1C` | Errors, destructive actions, "not found" |
| `--color-danger-subtle` | `#FEF2F2` | Error banner bg |
| `--color-citation-highlight` | `#FEF08A` | PDF span highlight on citation click |
| `--color-streaming-cursor` | `#2C5282` | Streaming-token blinking caret |

### 3.3 Token table (dark mode)

| Token | Hex | Notes |
|---|---|---|
| `--color-bg` | `#0C0A09` | App background (warm near-black, NOT pure black — pure black has too much contrast against the white PDF) |
| `--color-bg-subtle` | `#1C1917` | Sidebar, chat input bg |
| `--color-bg-muted` | `#292524` | Cards, hover states |
| `--color-bg-emphasis` | `#3F3F46` | Active row, selected document |
| `--color-border` | `#292524` | Default borders |
| `--color-border-strong` | `#44403C` | Input borders, focused |
| `--color-fg` | `#FAFAF9` | Primary text (warm white) |
| `--color-fg-muted` | `#A8A29E` | Secondary text |
| `--color-fg-subtle` | `#78716C` | Tertiary text |
| `--color-accent` | `#5B8BC4` | Brand — lifted brightness for dark-mode contrast (4.6:1 on bg) |
| `--color-accent-hover` | `#7BA3D4` | Hover |
| `--color-accent-subtle` | `#1A2A3F` | Selected state bg |
| `--color-accent-fg` | `#FFFFFF` | Text on accent buttons |
| `--color-success` | `#4ADE80` | |
| `--color-success-subtle` | `#0F2A1A` | |
| `--color-warning` | `#FBBF24` | |
| `--color-warning-subtle` | `#2A2010` | |
| `--color-danger` | `#F87171` | |
| `--color-danger-subtle` | `#2A1414` | |
| `--color-citation-highlight` | `#FACC15` | More saturated for visibility on dark chrome |
| `--color-streaming-cursor` | `#5B8BC4` | |

### 3.4 Color usage rules
- **80/15/5 rule**: 80% neutrals (bg + fg + muted), 15% borders/subtle states, 5% accent. The accent should feel earned, not sprayed.
- **Never** use accent for body text. Accent is for: primary CTAs, links, focus rings, citation pills, streaming cursor, active nav item indicator.
- **Never** combine warning + danger in the same view — pick one severity.
- **Status colors are reserved** for status — don't use success-green for a "Save" button; use accent.
- **All interactive elements must hit WCAG AA contrast (4.5:1 for body, 3:1 for large)** — verified in CI via `axe-core`.

### 3.5 Tailwind v4 wiring
```css
/* app/globals.css */
@import "tailwindcss";

@theme {
  --color-bg: #FFFFFF;
  --color-bg-subtle: #FAFAF9;
  --color-fg: #1C1917;
  --color-accent: #2C5282;
  /* ... all tokens above */
}

@layer base {
  .dark {
    --color-bg: #0C0A09;
    --color-bg-subtle: #1C1917;
    --color-fg: #FAFAF9;
    --color-accent: #5B8BC4;
    /* ... dark overrides */
  }
}
```

Then in components: `<div className="bg-bg text-fg border-border">` — Tailwind picks the right token per theme automatically.

---

## 4. Typography

### 4.1 Font stack
```css
--font-sans: "Geist", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
--font-mono: "Geist Mono", ui-monospace, "SF Mono", "Cascadia Code", monospace;
--font-devanagari: "Noto Sans Devanagari", "Geist", sans-serif;  /* loaded only when Hindi UI shipped (v0.2) */
```

Loaded via `next/font/google`:
```tsx
import { Geist, Geist_Mono } from "next/font/google";
const geist = Geist({ subsets: ["latin"], variable: "--font-sans", display: "swap" });
const geistMono = Geist_Mono({ subsets: ["latin"], variable: "--font-mono", display: "swap" });
```

### 4.2 Hindi roadmap caveat
Geist does **not** include Devanagari glyphs. When v0.2 ships Hindi support:
- Add `Noto Sans Devanagari` via `next/font/google` (`subsets: ["devanagari"]`).
- Detect content script at render time (regex on Devanagari Unicode block `\u0900-\u097F`); if matched, swap to a CSS class that uses the Devanagari stack.
- Tested to produce no FOUC because both fonts use `display: swap` and `font-display: optional` for Devanagari.
- This decision is deferred from v0.1, but tokens and classes are defined now to avoid a refactor later.

### 4.3 Type scale (modular, ratio 1.200)
| Token | Size / line-height | Weight | Use |
|---|---|---|---|
| `--text-xs` | 12 / 16 | 500 | Timestamps, table meta, badges |
| `--text-sm` | 13 / 18 | 400 | Secondary labels, sidebar items, button text |
| `--text-base` | 14 / 20 | 400 | **Default body** — chat messages, document list, settings |
| `--text-md` | 15 / 22 | 400 | PDF viewer text overlays, modal body |
| `--text-lg` | 16 / 24 | 500 | Section labels, modal titles |
| `--text-xl` | 18 / 26 | 500 | Page titles in app |
| `--text-2xl` | 22 / 30 | 600 | Empty-state headlines, settings page H1 |
| `--text-3xl` | 28 / 36 | 600 | Marketing landing only — never inside the app |
| `--text-display` | 40 / 48 | 600 | Marketing hero only |

**Body default is 14px**, not 16px. This is a deliberate density choice — 16px on a three-pane layout pushes too much off-screen for the target user. (Linear, Notion, and Stripe Dashboard all use 14px body.)

### 4.4 Weights
- 400 (Regular) — body
- 500 (Medium) — labels, button text, sidebar items
- 600 (Semibold) — headings, emphasis
- 700 (Bold) — **never** in the app; only in marketing display type

### 4.5 Tracking & line-height rules
- Headlines `≥ 22px`: `letter-spacing: -0.01em` (tightens slightly)
- Body `< 16px`: default tracking
- All-caps labels (badges, status pills): `letter-spacing: 0.04em`, `font-weight: 500`, `font-size: 11px`
- Line-height for body chat messages: `1.55` (slightly looser than UI default for readability of long answers)

### 4.6 Numerics
- `font-feature-settings: "tnum" 1, "ss01" 1` on all numeric displays (token counts, dates, citation page numbers, quota widget). Geist has excellent tabular numerals.
- Dates always render in `DD MMM YYYY` format (`14 May 2026`) in the app — unambiguous for Indian users (avoids US/EU MM/DD vs DD/MM confusion entirely).

### 4.7 Markdown rendering (chat answers)
Rendered with `react-markdown` + `rehype-sanitize` + custom components:
- **Bold** maps to `font-weight: 600`.
- *Italic* used sparingly — only for emphasis within citations.
- Inline `code` uses `--font-mono`, `12.5px`, `--color-bg-muted` background, `4px` horizontal padding.
- Bullet lists: `• ` (Unicode bullet via `::marker`, `--color-fg-muted`); never decorated with custom icons.
- Numbered lists: tabular numerals, right-aligned in a 24px gutter.
- Headings inside answers (rare): h3 max — never h1/h2 (that hierarchy belongs to the page chrome, not to assistant output).

---

## 5. Layout

### 5.1 The three-pane shell (chat view)

```
┌──────────────────────────────────────────────────────────────────────┐
│  Top bar (52px)  │  Logo · Workspace switcher · Search · Avatar       │
├────────┬──────────────────────────────────┬──────────────────────────┤
│        │                                  │                          │
│  Left  │            Chat (center)         │       PDF Viewer         │
│  Pane  │                                  │       (Right Pane)       │
│        │                                  │                          │
│  280px │              flex-1              │   minmax(420px, 560px)   │
│        │                                  │                          │
│  Doc   │   - Conversation messages        │   - PDF rendered page    │
│  list  │   - Citation pills inline        │   - Page navigation      │
│  +     │   - Streaming cursor             │   - Citation highlight   │
│  Tags  │                                  │   - Zoom / fit-to-width  │
│        │   ─────────────────────────      │                          │
│        │   Composer (sticky bottom)       │                          │
│        │                                  │                          │
└────────┴──────────────────────────────────┴──────────────────────────┘
```

### 5.2 Grid specifications
- **CSS Grid** at the shell: `grid-template-columns: 280px 1fr minmax(420px, 560px);`
- **Left pane** is fixed-width, resizable down to 220px, up to 360px (`react-resizable-panels`); persisted to `localStorage`.
- **Right pane** is collapsible — when collapsed, an icon-only rail (48px) remains so users can re-expand. Persisted state.
- **Center pane** is fluid; `min-width: 480px` to prevent message rendering breakage.
- **Below 1024px viewport**: collapse to two-pane (chat + PDF, doc list becomes a slide-over).
- **Below 768px**: single-pane tabbed (Chat / PDF / Docs as bottom tabs). Mobile is a v0.2 polish target — v0.1 ships responsive but desktop-first.

### 5.3 Spacing scale (4px base)
| Token | px | Use |
|---|---|---|
| `--space-1` | 4 | Tight icon gap, badge padding |
| `--space-2` | 8 | Inline element gap, button inner padding |
| `--space-3` | 12 | Form field gap, list item padding |
| `--space-4` | 16 | Section gap inside a card, message gap in chat |
| `--space-5` | 20 | Page section gap |
| `--space-6` | 24 | Major section gap |
| `--space-8` | 32 | Top-level page padding |
| `--space-12` | 48 | Empty-state vertical rhythm |

### 5.4 Containers & corners
- **Border radius**: `4px` for inputs and small controls, `6px` for buttons and pills, `8px` for cards and modals, `12px` for the PDF viewer panel chrome. **Never** more than `12px` — rounded-3xl reads as consumer.
- **Borders over shadows**: prefer 1px borders (`--color-border`) to delineate surfaces. Shadows used only for: dropdowns (`shadow-sm`), modals (`shadow-md`), and the composer when scrolled (`shadow-[0_-4px_8px_-4px_rgba(0,0,0,0.04)]`).
- **No card-on-card stacking** — flat hierarchy with borders.

### 5.5 Layout primitives
| Component | Rules |
|---|---|
| `Stack` (vertical) | `display: flex; flex-direction: column;` + gap from spacing scale |
| `Row` (horizontal) | `display: flex; align-items: center;` + gap |
| `Cluster` | Wrapping row for tags, badges |
| `Sidebar` | Fixed-width column with `overflow-y: auto` |
| `Panel` | Bordered container with optional header bar |

---

## 6. Iconography

### 6.1 Library
**Lucide React** — exclusively. No Material Icons, no custom SVG icons, no icon mixing.

### 6.2 Sizing
| Context | Size | Stroke |
|---|---|---|
| Inline with `--text-sm` | 14 | 1.75 |
| Default UI (buttons, sidebar, top bar) | 16 | 1.75 |
| Large UI (empty states, modal headers) | 20 | 1.75 |
| Hero / illustrative | 24+ | 1.5 |

`stroke-width: 1.75` is **the** project default — Lucide's default is 2, which reads slightly heavy next to Geist; 1.75 sits more harmoniously.

### 6.3 Icon vocabulary (locked v0.1)
| Icon | Use |
|---|---|
| `MessageSquare` | New chat, conversation list item |
| `FileText` | Document |
| `FileUp` | Upload action |
| `Search` | Global search, in-doc search |
| `Quote` | Citation pill |
| `ExternalLink` | Citation jump-to-page action |
| `Sparkles` | **NEVER** — overused as "AI"; we don't decorate AI features with sparkles |
| `Bot` / `Cpu` | **NEVER** for assistant avatar — see 7.1 |
| `Loader2` | Loading spinner (always rotating, animation only) |
| `Check`, `X`, `AlertTriangle`, `Info` | Status |
| `ChevronDown/Right` | Disclosure |
| `Settings`, `User`, `LogOut` | Account |
| `Sun`, `Moon`, `Monitor` | Theme switcher |
| `PanelLeftClose`, `PanelRightClose` | Pane collapse |
| `Trash2` | Destructive only — paired with confirmation |

### 6.4 Color rules for icons
- Default: `currentColor` (inherits text color).
- Active state: `--color-accent`.
- Destructive context: `--color-danger`.
- Status icons keep their semantic color (`Check` = success-green, `AlertTriangle` = warning, `X` in error context = danger).
- **Never** apply gradients to icons.

---

## 7. Component Patterns (key components only)

### 7.1 Assistant message
- **No avatar circle, no bot icon.** A small 12px tabular `DocuMentor` label in `--color-fg-subtle` above the message — that's all.
- Message body uses `--text-base`, `line-height: 1.55`.
- Inline citation pills appear at the end of factual sentences: `[¶ 23]` — small chip with `--color-accent-subtle` bg, `--color-accent` fg, 11px tabular numerals, page icon (`Quote`, 12px). Hover reveals a popover with the cited snippet (320px wide, dark in light mode for contrast — Linear-style).
- Click a citation pill → right pane scrolls + highlights that span on the PDF page with `--color-citation-highlight`. Highlight fades to half-opacity after 3 seconds, persists for the session.
- Streaming: tokens render character-by-character with a 2px-wide blinking caret in `--color-streaming-cursor`. No "typing dots" — they read juvenile to this audience.

### 7.2 User message
- Right-aligned, `max-width: 70%`, `--color-bg-muted` background, `--color-fg` text, `8px` border radius (square corner on bottom-right corner removed for "tail" effect — subtle, not cartoonish).

### 7.3 Composer (chat input)
- Sticky bottom of center pane with `--space-4` padding.
- Multi-line auto-grow `<textarea>` (1–8 rows), `--text-base`, `--font-sans`.
- Above the textarea: a small chip row showing the active document scope ("Asking across: GST Notice 2024-25 ABC Pvt Ltd.pdf · ✕"); click ✕ to expand to all-docs scope.
- Below the textarea: left = scope toggle (`Single doc` / `All my docs`), right = quota widget (`47/100 questions`) + send button.
- Send button: `--color-accent` filled, `Loader2` icon when streaming, disabled state at 30% opacity. Cmd/Ctrl+Enter to send.
- "Stop streaming" replaces send during stream — same position, `Square` icon, `--color-danger` outline.

### 7.4 Document list (left pane)
- Section header: tabular small caps, `--text-xs`, `--color-fg-muted`, `letter-spacing: 0.04em`.
- Each row: `FileText` icon (16px) + title (truncate-1) + page count chip + status dot (success/warning/danger).
- Hover: `--color-bg-muted`. Selected: `--color-accent-subtle` + 2px left border in `--color-accent`.
- Right-click context menu: Rename, Tag, Delete.
- Empty state: centered `FileUp` icon (48px, `--color-fg-subtle`), "Drop a PDF or click to upload" — this region is *also* the dropzone for the entire left pane.

### 7.5 PDF viewer (right pane)
- Header bar (40px): document title (truncate) + page X/Y + zoom controls + collapse pane.
- Background: `--color-bg-muted` (gives a subtle "paper on desk" feel — never pure white-on-white).
- Page itself: white card, 1px `--color-border`, no shadow.
- Citation highlight: `--color-citation-highlight` overlay, `mix-blend-mode: multiply` so underlying text stays legible.
- Continuous scroll between pages (not paginated arrows) — matches Acrobat/Preview muscle memory.

### 7.6 Quota widget
- Pill with current/max, `--text-xs` tabular nums.
- Background interpolates from `--color-bg-muted` (0–60%) → `--color-warning-subtle` (60–90%) → `--color-danger-subtle` (90–100%) based on usage.
- At ≥ 90%, becomes a button that opens upgrade modal.

### 7.7 Buttons
| Variant | Bg | Border | Fg | Use |
|---|---|---|---|---|
| Primary | `--color-accent` | none | `--color-accent-fg` | Send, Submit, Upload |
| Secondary | `--color-bg` | `--color-border-strong` 1px | `--color-fg` | Cancel, secondary actions |
| Ghost | transparent | none | `--color-fg-muted` | Tertiary actions, icon buttons |
| Destructive | `--color-bg` | `--color-danger` 1px | `--color-danger` | Delete, irreversible |

Sizes:
- `sm`: 28px height, `--text-sm`, 8px h-padding
- `md` (default): 32px height, `--text-sm`, 12px h-padding
- `lg`: 40px height, `--text-base`, 16px h-padding

Hover transitions: 120ms ease-out on background-color only — no scale, no glow.

### 7.8 Form fields
- Height: 32px (`md`).
- Background: `--color-bg`.
- Border: 1px `--color-border-strong`.
- Focus: 2px ring in `--color-accent` at 30% opacity (offset 0), border becomes solid `--color-accent`.
- Error state: border + ring in `--color-danger`, error message below in `--text-sm` `--color-danger`.
- Labels above field, `--text-sm` `--color-fg-muted`, `--space-2` gap.

### 7.9 Modals
- `448px` default width, `8px` border radius, `--color-bg`, 1px `--color-border`, `shadow-md`.
- Backdrop: `rgba(12, 10, 9, 0.4)` (warm-black at 40%).
- Header: `--text-lg` semibold, with close `X` in top-right (32×32 ghost button).
- Footer: actions right-aligned, primary on the right.
- Esc and click-outside both dismiss; destructive modals require explicit click on Cancel.

### 7.10 Empty states
- Icon (48px, `--color-fg-subtle`) → headline (`--text-lg`, `--color-fg`) → one-line description (`--text-sm`, `--color-fg-muted`) → optional primary action.
- Centered, max-width 320px, vertical rhythm via `--space-4`.

---

## 8. Motion

### 8.1 Principles
- **Motion serves comprehension, not delight.** If an animation doesn't help the user understand a state change, it doesn't ship.
- All animations respect `prefers-reduced-motion: reduce` — no exceptions.

### 8.2 Duration & easing
| Type | Duration | Easing |
|---|---|---|
| Hover state (color, opacity) | 120ms | `ease-out` |
| Disclosure (expand/collapse) | 180ms | `cubic-bezier(0.4, 0, 0.2, 1)` |
| Modal in/out | 200ms | `cubic-bezier(0.16, 1, 0.3, 1)` (slight overshoot for in) |
| Toast slide-in | 240ms | `cubic-bezier(0.16, 1, 0.3, 1)` |
| Pane resize | none — instant | — |
| Streaming caret blink | 1s infinite | `step-end` (binary, not smooth) |

### 8.3 Where motion is explicitly forbidden
- Page transitions (instant).
- Button hover (no scale, no shadow growth — color only).
- Theme switch (instant — no fade between modes; transitions cause flash-of-wrong-text).
- Citation pill render (instant — they appear with the rest of the message).

### 8.4 Library
- `framer-motion` for modal/toast/disclosure.
- Plain CSS transitions for hover and color changes.
- No Lottie, no spring physics, no parallax.

---

## 9. Streaming UX (the hardest design problem)

Streaming the LLM response is where most AI products feel cheap or anxious. Our rules:

1. **First token must arrive in ≤ 1.5 sec p95** — this is a design budget that constrains the backend (per `context/spec.md` §4.2). Anything slower needs a skeleton.
2. **No skeleton if first token < 1.5s** — the streaming text *is* the loading state.
3. **If retrieval takes longer than 800 ms**, show a single inline status above the assistant label: *"Searching 23 pages…"* — not "Thinking…", not a spinner with sparkles. The status updates once: *"Drafting answer…"* when generation starts, then disappears as tokens arrive.
4. **Citation pills appear after** the message finishes streaming, not during — they materialize all at once with a 120ms fade-in. This avoids reflow during streaming and reads as "checked and verified."
5. **The streaming caret is a 2px vertical bar in `--color-accent`**, blinking at 1Hz, sitting at the cursor position. When streaming completes, it disappears (does not stay as a "ready" indicator).
6. **Stop button** replaces send during stream, in `--color-danger` outline. Stopping mid-stream keeps the partial response visible with a small italic note: *"Response stopped."*

---

## 10. Accessibility (WCAG 2.2 AA mandatory, AAA where possible)

### 10.1 Non-negotiable requirements
- **Color contrast**: all text ≥ 4.5:1, large text ≥ 3:1, UI components ≥ 3:1. Verified by `axe-core` in CI.
- **Keyboard-first**: every interactive element reachable via Tab; focus ring (`2px --color-accent` ring with 2px offset) always visible — never `outline: none` without replacement.
- **Skip link** to main content at top of page (visually hidden until focused).
- **Semantic HTML**: `<button>` for buttons, `<a>` for links, `<nav>`, `<main>`, `<aside>` landmarks. No clickable `<div>`s.
- **ARIA only when semantics aren't enough** — e.g., `aria-live="polite"` on streaming message container so screen readers announce new tokens.
- **Form labels** programmatically associated (`<label htmlFor>` or `aria-labelledby`).
- **Modal focus trap** + return focus to trigger on close.
- **PDF citations** announced to screen readers as "Citation, page 23, opens source in viewer."

### 10.2 Specific patterns
- **Streaming messages**: announced to AT once after stream completes (not per-token), via `aria-live="polite"` on the final assembled message and `aria-busy="true"` during streaming.
- **Quota widget**: `aria-label="47 of 100 questions used this month"` — never just visual.
- **Citation pills**: `<button>` with `aria-label="Citation: page 23 of GST Notice. Opens source in viewer."`
- **Theme switcher**: 3-state segmented control with `role="radiogroup"`, each option as `role="radio"` with proper `aria-checked`.

### 10.3 Hindi accessibility (v0.2)
- `<html lang>` updates dynamically when content language changes.
- Devanagari font sized 1px larger than Latin to maintain visual parity (Devanagari glyphs read smaller at the same px size).

---

## 11. Marketing Site (separate aesthetic guidance)

The marketing landing page (`/`, `/pricing`, `/legal`) follows the **same design tokens** but with looser rules:
- Hero typography can use `--text-display` (40px+).
- More generous whitespace (`--space-12` between sections).
- One product screenshot, one testimonial section, one pricing table, one FAQ — no carousels, no video autoplay, no chat bubbles.
- A single subtle texture allowed: a 4% noise overlay on the hero section bg (`background-image: url('/grain.svg')`).
- Hero CTA uses primary button `lg` size — no decorations.

What we don't do on marketing:
- No "Trusted by [logos you've never heard of]" until we have actual logos.
- No animated testimonials.
- No "Built with AI" badges or floating chat widgets.

---

## 12. Implementation Stack

| Concern | Choice |
|---|---|
| CSS framework | Tailwind CSS v4 |
| Component primitives | Radix UI (via shadcn/ui) |
| Composition | shadcn/ui (copy-paste, customized) |
| AI-specific UI | Vercel AI Elements (`ai-elements/`), customized to match this token system |
| Theme switching | `next-themes` |
| Icons | Lucide React |
| Fonts | `next/font/google` for Geist + Geist Mono |
| Markdown | `react-markdown` + `remark-gfm` + `rehype-sanitize` |
| Code highlighting (citation snippets) | `shiki` with `vesper` theme (single theme both modes) |
| Motion | `framer-motion` |
| PDF rendering | `react-pdf` (pdf.js wrapper) |
| Resizable panes | `react-resizable-panels` |
| Toasts | `sonner` |
| Forms | `react-hook-form` + `zod` |
| Accessibility testing | `axe-core` in Playwright e2e + `@axe-core/react` in dev |

### 12.1 shadcn/ui customizations needed
shadcn defaults are close but require these overrides:
- Replace shadcn's default radius scale with our 4/6/8/12 scale.
- Replace shadcn's default `slate`/`zinc` palette with our token names.
- Override Button variants to match §7.7.
- Replace shadcn's default Input height (40px) with 32px.

A `components.json` config file in the repo locks the install behavior so future shadcn additions inherit our tokens.

---

## 13. Folder Structure (frontend additions to spec.md §10)

```
apps/web/
├── app/
│   ├── layout.tsx                    # font loading, theme provider, html lang
│   └── globals.css                   # Tailwind v4 @theme block with all tokens
├── components/
│   ├── chat/
│   │   ├── assistant-message.tsx
│   │   ├── user-message.tsx
│   │   ├── citation-pill.tsx
│   │   ├── citation-popover.tsx
│   │   ├── composer.tsx
│   │   ├── streaming-caret.tsx
│   │   └── stop-button.tsx
│   ├── pdf/
│   │   ├── viewer.tsx
│   │   ├── page-controls.tsx
│   │   └── citation-highlighter.tsx
│   ├── shell/
│   │   ├── top-bar.tsx
│   │   ├── doc-list-pane.tsx
│   │   ├── pane-resizer.tsx
│   │   └── theme-switcher.tsx
│   ├── ui/                           # shadcn primitives, customized
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── modal.tsx
│   │   ├── badge.tsx
│   │   └── ...
│   └── widgets/
│       ├── quota-widget.tsx
│       ├── upload-zone.tsx
│       └── empty-state.tsx
├── lib/
│   ├── theme.ts                      # next-themes config
│   ├── tokens.ts                     # exports token names as TS constants for charts/SVG
│   └── format.ts                     # date, number, citation formatters
└── styles/
    └── pdf-overrides.css             # pdf.js theme overrides
```

---

## 14. Design Review Checklist (every PR with UI changes)

- [ ] Renders correctly in **both** light and dark modes.
- [ ] All text passes WCAG AA contrast (`axe-core` clean).
- [ ] Keyboard nav works end-to-end; focus ring visible on every interactive.
- [ ] No `console.warn` from React on missing `key`, `alt`, `aria-*`.
- [ ] Spacing uses scale tokens, not arbitrary px.
- [ ] Colors use tokens, not hex literals.
- [ ] Font sizes use scale tokens, not arbitrary px.
- [ ] Border radius is one of: 4, 6, 8, 12 — nothing else.
- [ ] No new icons outside the locked Lucide vocabulary (§6.3) — if needed, propose addition with rationale.
- [ ] Animations respect `prefers-reduced-motion`.
- [ ] Mobile (375px) doesn't break — even if mobile is v0.2 polish.
- [ ] No purple gradients, glassmorphism, sparkles, or "AI shimmer."
- [ ] If `axe-core` flags any violation: blocked.

---

## 15. Open Questions

1. **Q**: Should citation pills show page number `[p. 23]` or paragraph marker `[¶ 23]`?
   **Hypothesis**: page number is more useful (matches PDF viewer scroll target); paragraph marker is more academic/legal.
   **How to resolve**: A/B with users in phase 9 of `context/spec.md`. Default to `[p. 23]` for v0.1.

2. **Q**: When the user collapses the right (PDF) pane, do we expand center to fill, or hold the layout and show a 48px rail?
   **Hypothesis**: hold the rail — visual stability matters more than extra chat width for legal users.
   **How to resolve**: ship rail variant; revisit if users complain.

3. **Q**: For Indian users with slower connections, should we lazy-load Geist or accept a small FOUT with system fallback?
   **Decision (locked)**: `next/font` with `display: swap` + system fallback in the stack. Geist loads in <100 KB woff2; acceptable.

4. **Q**: Status pills — capitalize as `Ready`, `READY`, or `ready`?
   **Decision (locked)**: `Ready` (sentence case). All-caps is 1980s enterprise; lowercase is consumer.

5. **Q**: Do we support a "high-contrast" mode beyond standard light/dark for accessibility?
   **Decision (deferred)**: rely on system high-contrast mode forwarding; revisit only if user feedback demands it.

---

## 16. Definition of Done (design)

- [ ] All tokens (color, spacing, type, radius) defined in `globals.css` + mirrored in `lib/tokens.ts`.
- [ ] Dark mode parity: every screen verified in both modes.
- [ ] shadcn/ui customized to match token system.
- [ ] Lucide icon vocabulary respected throughout (no rogue icons).
- [ ] Storybook (or equivalent — `ladle` is lighter) covers: Button, Input, Modal, AssistantMessage, UserMessage, CitationPill, QuotaWidget, EmptyState.
- [ ] `axe-core` zero violations on every page in CI (Playwright + `@axe-core/playwright`).
- [ ] Lighthouse Accessibility score ≥ 95 on chat page.
- [ ] Visual regression baseline captured (Playwright screenshots) for the chat page in both themes.
- [ ] Design tokens documented in `docs/design-system.md` with screenshots.

---

*This design system is the visual contract. Like the spec, it's a living doc — but every change to a token requires a PR, a screenshot diff, and a one-line rationale. Tokens are not preferences; they are the product's voice.*
