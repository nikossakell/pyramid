---
name: PYRAMID
description: A children's food diary kept as a sticker album. Navy cover, white pages, one food at a time.
colors:
  action-orange: "#ff5a1f"
  action-orange-pressed: "#e84a12"
  help-yellow: "#ffc629"
  help-yellow-pressed: "#eab106"
  help-surface: "#fff4d6"
  card-magenta: "#b1318e"
  card-magenta-tint: "#f8e4f2"
  group-green: "#23843a"
  absent-grey: "#8b92a3"
  cover-navy: "#101c45"
  cover-navy-raised: "#1c2c66"
  page-white: "#ffffff"
  page-alt: "#f3f5f9"
  slot-grey: "#e8ebf2"
  slot-grey-pressed: "#dde1ea"
  line: "#c8cedb"
  ink: "#0d1220"
  ink-muted: "#4f5770"
  ink-pressed: "#262c3d"
  sticker-face: "#ffe6d8"
  dark-page: "#0b1330"
  dark-slot: "#16214c"
  dark-line: "#2b386b"
  dark-cover: "#060c24"
  dark-ink-muted: "#b9c0d6"
  dark-sticker-face: "#3a2a3a"
typography:
  display:
    fontFamily: "'Sofia Sans Extra Condensed', 'Sofia Sans', 'Arial Narrow', sans-serif"
    fontSize: "36px"
    fontWeight: 900
    lineHeight: 0.95
    letterSpacing: "0.005em"
  food-name:
    fontFamily: "'Sofia Sans Extra Condensed', 'Sofia Sans', 'Arial Narrow', sans-serif"
    fontSize: "40px"
    fontWeight: 900
    lineHeight: 0.92
  cover-title:
    fontFamily: "'Sofia Sans Extra Condensed', 'Sofia Sans', 'Arial Narrow', sans-serif"
    fontSize: "34px"
    fontWeight: 900
    lineHeight: 1
    letterSpacing: "0.005em"
  title:
    fontFamily: "'Sofia Sans Extra Condensed', 'Sofia Sans', 'Arial Narrow', sans-serif"
    fontSize: "28px"
    fontWeight: 900
    lineHeight: 1
    letterSpacing: "0.005em"
  action:
    fontFamily: "'Sofia Sans Extra Condensed', 'Sofia Sans', 'Arial Narrow', sans-serif"
    fontSize: "22px"
    fontWeight: 900
    lineHeight: 1
    letterSpacing: "0.01em"
  heading:
    fontFamily: "'Sofia Sans', 'Noto Sans', system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 800
    lineHeight: 1.33
  body:
    fontFamily: "'Sofia Sans', 'Noto Sans', system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "'Sofia Sans', 'Noto Sans', system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.43
  caption:
    fontFamily: "'Sofia Sans', 'Noto Sans', system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 500
    lineHeight: 1.38
rounded:
  r8: "8px"
  r12: "12px"
  tile: "14px"
  r16: "16px"
  page: "18px"
  panel: "20px"
  slot: "22px"
  sheet: "28px"
  pill: "999px"
spacing:
  s4: "4px"
  s8: "8px"
  s12: "12px"
  s16: "16px"
  s20: "20px"
  s24: "24px"
  s32: "32px"
  s48: "48px"
  touch: "44px"
components:
  button-primary:
    backgroundColor: "{colors.action-orange}"
    textColor: "{colors.ink}"
    typography: "{typography.action}"
    rounded: "{rounded.r16}"
    padding: "0 20px"
    height: "56px"
  button-primary-pressed:
    backgroundColor: "{colors.action-orange-pressed}"
    textColor: "{colors.ink}"
  cta-waiting:
    backgroundColor: "{colors.slot-grey}"
    textColor: "{colors.ink}"
    typography: "{typography.heading}"
    rounded: "{rounded.r16}"
    height: "58px"
  button-secondary:
    backgroundColor: "{colors.page-white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r16}"
    height: "56px"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    height: "44px"
  button-destructive:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.page-white}"
    rounded: "{rounded.r16}"
    height: "56px"
  help-button:
    backgroundColor: "{colors.help-yellow}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0 15px 0 11px"
    height: "44px"
  nav-tab-active:
    backgroundColor: "{colors.action-orange}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    width: "56px"
    height: "30px"
  chip-selected:
    backgroundColor: "{colors.cover-navy}"
    textColor: "{colors.page-white}"
    rounded: "{rounded.pill}"
    height: "44px"
  portion-tile:
    backgroundColor: "{colors.page-white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r16}"
    height: "92px"
  portion-tile-selected:
    backgroundColor: "{colors.cover-navy}"
    textColor: "{colors.page-white}"
  sticker-slot:
    backgroundColor: "{colors.slot-grey}"
    rounded: "{rounded.slot}"
    height: "178px"
  food-sticker:
    backgroundColor: "{colors.sticker-face}"
    textColor: "{colors.ink}"
    size: "56px"
  ai-label:
    backgroundColor: "{colors.card-magenta}"
    textColor: "{colors.page-white}"
    rounded: "{rounded.pill}"
    height: "24px"
    padding: "0 9px"
  group-chip:
    backgroundColor: "{colors.group-green}"
    textColor: "{colors.page-white}"
    rounded: "{rounded.pill}"
    height: "34px"
  input:
    backgroundColor: "{colors.page-white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.tile}"
    padding: "0 16px"
    height: "56px"
---

# Design System: PYRAMID

## Overview

**Creative North Star: "The Sticker Album"**

Logging a meal is filling a sticker album. A navy cover holds every header and the navigation; the pages are white, with recessed grey slots waiting to be filled. Each food is a die-cut sticker. The child checks one food at a time, and «Σωστό» sticks the meal onto that day's page. History is the album: one page per day.

The system is kiosk-plain and tactile, not playful-cute. Display type is tall, heavy, italic caps; UI type is a calm grotesque. Colour is spent by role, never by mood: one orange for the one action, yellow only for Help, magenta only for AI and cards, green only for a food group that is present. Nothing is scored, ranked, counted or marked red. Slight tilts (−6° to +5°) on stickers, the cover mark and the log button are the world's native "hand-stuck" gesture.

Fonts and logo are served from the app itself: no third-party font or asset requests, because a request to a third party would leak the child's IP address outside the university.

**Key Characteristics:**
- Navy cover shell (TopBar, BottomNav, SideNav) over white album pages.
- Recessed grey slots (inset shadow) and raised white-edged stickers (soft drop shadow): the only two depths.
- Sofia Sans Extra Condensed 900 italic caps for names, titles and the main action; Sofia Sans for everything else.
- One-at-a-time confirmation (S08) with a strip on the cover kept in sync with the focused sticker.
- Fixed semantic colour roles, identical in light and dark themes for text on orange and yellow.

## Colors

A role-locked palette on a navy-and-white album: five semantic hues, each with exactly one job.

### Primary
- **Action Orange** (action-orange): the one action per screen (save CTA, log button, active nav pill, focus ring, "needs a portion" dot, dashed border of an unanswered portion group). Text and icons on it are always ink, through `--color-on-primary`, which does not change in dark theme. Pressed state is action-orange-pressed.

### Secondary
- **Card Magenta** (card-magenta): cards and anything the AI produced: the «πρόταση AI» label, the new-cards dot on the Cards tab, text selection. Text on it is white. Its tint (card-magenta-tint) is reserved for card surfaces.

### Tertiary
- **Help Yellow** (help-yellow): the Help button and the Help sheet surface (help-surface) only. Ink text. Same in dark theme.
- **Group Green** (group-green): a food group that is present (group icons on day pages, group chips on meal detail, done marks). White text.

### Neutral
- **Cover Navy** (cover-navy) and **Cover Navy Raised** (cover-navy-raised): the album cover. Headers, navigation, selected portion tiles, selected chips, the current meal row. Raised navy is hover on the cover and the background of strip stickers that are not current. Muted text on navy is white at 76%; dividers on navy are white at 22%.
- **Page White** (page-white) and **Page Alt** (page-alt): page background; page-alt is the backdrop behind day pages (S12) and empty states, and the hover fill on white controls.
- **Slot Grey** (slot-grey): recessed album slots, quiet day pages, the waiting CTA, disabled controls.
- **Line** (line): 1.5–2px borders of tiles, day pages and empty slot dashes.
- **Ink** (ink) and **Ink Muted** (ink-muted): text; ink also fills destructive buttons and the "πρόσθεσες εσύ" chip.
- **Absent Grey** (absent-grey): icons and outlines only, for absent groups and unselected portion heaps. Never text, never a fill.
- **Sticker Face** (sticker-face): the warm face inside a food sticker's white edge.
- Dark theme remaps page, slot, line, cover, muted text and sticker face to the `dark-*` tokens; ink and on-ink swap. Orange, yellow, magenta and green do not change.

### Fridge Fight card tiers
A card's tier says how hard the **card** is to get from a pack, never how good the food is. It is fixed per card (`set` in `cards.json`): starter, uncommon (`#2c9a68`), rare (`#3f82e8`), epic (`#7a55d6` on `#2b1c63`). The tier always shows twice: as colour (frame, art backdrop, pack rays) and as one, two or three white diamonds (`TierMark`). These hues are used only on game cards; orange still means selected or action. The words appear only next to «κάρτα», in the feminine (ασυνήθιστη, σπάνια, επική).

A conic **foil** gradient exists as a token (`--foil`) and is reserved for a newly granted card only. No shipped surface uses it yet.

### Named Rules
**The One Job Rule.** Each hue has one meaning. Orange is the action, yellow is Help, magenta is AI and cards, green is "present". Never borrow a hue for decoration or emphasis.

**The Ink-On-Orange Rule.** Text on orange or yellow is always ink (`--color-on-primary`), in every theme. White on orange is forbidden.

**The No-Red Rule.** Nothing missing, absent or wrong is ever red. Absent is grey outline; an error is ink on slot grey.

## Typography

**Display Font:** Sofia Sans Extra Condensed, Italic 800–900 (with Sofia Sans, Arial Narrow)
**Body Font:** Sofia Sans, variable 400–800 (with Noto Sans, system-ui)

**Character:** Tall condensed italic caps read like album stamping and fit long Greek food names in a narrow column; the plain grotesque keeps instructions and labels quiet. Both are self-hosted woff2 (Google Fonts Sofia Sans v20 and Sofia Sans Extra Condensed v6, greek + latin subsets, OFL) under `frontend/public/fonts/`.

All sizes multiply by `--text-scale` (1, 1.125, 1.25).

### Hierarchy
- **Food name** (900 italic caps, 40px, 0.92; 52px expanded): the focused food in S08.
- **Display** (900 italic caps, 36px, 0.95): screen headlines.
- **Cover title** (900 italic caps, 34px, 1; 40px expanded): TopBar title and the S08 cover headline «ΒΡΗΚΑ ΑΥΤΑ. ΕΙΝΑΙ ΣΩΣΤΑ;».
- **Title** (900 italic caps, 28px, 1): section and day-page titles (day pages 26px, quiet days 22px).
- **Action** (900 italic caps, 22–23px, 1): the primary button and CTA label; portion tiles and candidate tiles use the same face at 800–900, 20–21px.
- **Heading** (Sofia Sans 800, 18px, 1.33): questions and sub-heads.
- **Body** (Sofia Sans 400, 16px, 1.5): prose, max 34ch in empty states.
- **Label** (Sofia Sans 500, 14px, 1.43) and **Caption** (500, 13px, 1.38): meta, pager, statuses.

### Named Rules
**The Caps-Are-Names Rule.** Condensed italic caps are for names, titles and the main action. Instructions, statuses and secondary buttons stay in Sofia Sans sentence case. Greek caps drop their accents (lang="el").

**The Waiting-Voice Rule.** When the primary CTA cannot act yet, it drops to Sofia Sans 800 sentence case on slot grey and says what is missing.

## Layout

Three widths, mirrored in `composables/useBreakpoint.ts`:

- **Compact (<600px)**: one column. Cover on top, page scrolling, footer CTA, BottomNav (5 columns, centre log button raised 30px above the bar).
- **Medium (600–1023px)**: same as compact; header contents, body and footer constrained to a 640px centred column while the cover and nav run full width.
- **Expanded (≥1024px)**: fixed 240px navy SideNav replaces BottomNav; content up to 1200px centred, 32px side padding; TopBar becomes a 72px page header (mark and avatar move to the SideNav). Bottom sheets become centred 560px dialogs; Help becomes a 400px right drawer.

Spacing runs on a 4px base (4, 8, 12, 16, 20, 24, 32, 48). Screen body padding is 12–16px with 16px gaps; touch targets are never under 44px.

Screen patterns:
- **S08 confirm, one at a time.** Compact: the cover holds back, meal select, Help, headline and a horizontal sticker strip (58px minis; a 14px orange dot means "needs a portion", a white check means done; dashed tile adds a food). The page shows the current food in a 178px recessed slot, its name, the AI or "you added" label, and three 92px portion tiles. The footer CTA either saves («Σωστό, αποθήκευσε») or names what is missing and jumps to that food. Expanded: a 12-column grid, slot | details across 8 columns and a sticky 4-column "Σε αυτό το γεύμα" panel holding the meal select, the meal list and the CTA; keys 1/2/3 pick a portion and ←/→ move between foods.
- **S12 history as day pages.** Each day is a white page (18px radius, 1.5px line ring) on page-alt, with green group icons and meal rows carrying up to three overlapping 32px stickers. Days with nothing logged are quiet slot-grey pages. Expanded: a 7-column week of pages; from 1280px a sticky 4-column meal panel.
- **S14 / S15 Fridge Fight.** The door, levels and cards follow the theme; the battle always has a dark frame. Focus rings are ink on light surfaces and light blue (`#7fc8ff`) only inside the battle. See `docs/game/README.md`.

## Elevation & Depth

Two physical depths and nothing in between: slots are pressed into the page, stickers sit on top of it. Panels and day pages are flat, outlined by a ring rather than lifted.

### Shadow Vocabulary
- **Recess** (`inset 0 2px 6px rgba(13,18,32,0.1)`): album slots that wait for a sticker.
- **Sticker** (`0 4px 7px -2px rgba(13,18,32,0.32)`): food stickers.
- **Ring panel** (`0 0 0 1.5px line, 0 18px 30px -24px rgba(13,18,32,0.5)`): the expanded side panels in S08 and S12.
- **Cover lift** (`0 8px 16px -6px rgba(0,0,0,0.5)` plus a 4px navy halo): the raised log button on BottomNav; the SideNav log button uses `0 8px 16px -8px rgba(0,0,0,0.6)`.
- **Sheet** (`0 -8px 32px rgba(13,18,32,0.18)`): bottom sheets.

### Named Rules
**The Two Depths Rule.** Something waiting is recessed; something placed is raised. Do not add a third elevation level for emphasis.

## Shapes

Soft rectangles at small scale, rounder as things get bigger: 8px keycaps and group icons, 14px tiles and inputs, 16px buttons and portion tiles, 18px day pages, 20px panels and empty states, 22px sticker slots, 28px sheets, pills for chips, nav pills, labels and Help.

The food sticker is the one irregular form: a hand-cut blob (`border-radius: 44% 52% 48% 50% / 50% 46% 54% 48%`) with a solid white edge 6% of its size (minimum 2px), tilted ±4–5°. Empty places are drawn as 2–3px dashed line-coloured outlines, often tilted −4°. Pending or needed states use dashed borders (orange dashes on unanswered portion tiles).

## Components

### Buttons
Tactile and stamped.
- **Shape:** 16px radius, 56px tall (58px for footer CTAs), full width by default.
- **Primary:** action orange, ink label in action type. Pressed darkens to action-orange-pressed; all pressables scale to 0.97 on press over 160ms ease-out and dim to 96% brightness on hover.
- **Waiting CTA:** slot grey, ink Sofia Sans 800 sentence case with a 10px orange dot, naming what is missing; tapping it jumps to that food.
- **Secondary:** white with a 2px ink border. **Ghost:** underlined text, 44px. **Destructive:** ink fill, on-ink text.
- **Disabled:** slot grey with muted text; primary drops its display face.
- **Focus:** 3px orange outline, 2px offset, everywhere.

### Chips
- **Style:** 44px pills, 1.5px absent-grey outline on white, Sofia Sans 500.
- **Selected:** navy fill, white 800 text, 2px navy border. On the cover the meal selector is a transparent pill with a 60% white border.
- **Labels:** 24px pills: magenta «πρόταση AI» with sparkle, ink «πρόσθεσες εσύ». Group chips are 34px green pills with the group pictogram.

### Cards / Containers
- **Day page:** white, 18px, 1.5px line ring, rows separated by 1px slot-grey rules; the open meal row turns navy.
- **Slot:** slot grey, 22px, recess shadow. An unmatched food uses a white slot with a 2.5px line ring and shows the spoken name in muted caps.
- **Empty state:** page-alt, 20px, centred, with a tilted dashed empty slot.

### Inputs / Fields
- **Style:** 56px, 14px radius, 2px absent-grey border, white, 18px text.
- **Focus:** navy border plus a 3px orange glow at 35%.
- **Error / Disabled:** slot-grey fill; error borders in ink, never red.

### Navigation
- **BottomNav (compact, medium):** navy, 84px plus safe area, labels 12.5px 600 in 76% white. Active tab: orange 56×30 pill with ink icon and 800 label, plus `aria-current`. The log button is a 58px orange rounded square tilted −6° that rises above the bar.
- **SideNav (expanded):** fixed 240px navy, white-wordmark logo, an orange 54px «ΚΑΤΑΓΡΑΦΗ» button in action type, the same four items with orange active pills, profile pinned at the bottom.
- **TopBar (cover):** navy, 56px row (72px expanded), cover-title type; root screens show the logo mark on a white tag tilted −4°; Help is always at the right edge.
- **History tabs:** on the cover, white 800 text with a 4px orange underline when selected.

### Food Sticker (signature)
A die-cut sticker showing the food group pictogram (24px line icon set, scaled to 50% of the sticker) or, when the group is unknown, the name's initial in 900 italic. There is no per-food artwork. Sizes in use: 32 and 38–42 (lists, strip), 64–72 (meal detail), 136 compact / 168 expanded (S08 slot). An empty sticker is a dashed outline with no fill.

### Portion Selector (signature)
Three 92px tiles (68px compact variant), each a heap silhouette (small, medium, large) above a caps word. No grams, no numbers. Unanswered: orange dashed borders. Selected: navy tile, white text, orange heap. Arrow keys move within the radiogroup.

### Motion
- **Next food (S08):** enters from 36px to the side over 240ms `cubic-bezier(0.23, 1, 0.32, 1)` with fade; the old one exits 24px the other way in half the time (120ms ease-in). A horizontal swipe advances.
- **Page change:** a short cross-fade of the page content (`src/lib/pageTransition.ts`, `--motion-page`); the navigation stays still. Browsers without View Transitions simply switch.
- **Accordions:** `ui/Disclosure` animates height; sheets and dialogs leave with motion as well as enter.
- **Press:** scale 0.97, 160ms ease-out. **State colour:** 180ms.
- **Reduced motion** (OS setting or in-app choice) zeroes `--motion` and `--motion-slide` and removes the press scale; spinners slow to 2s.

### Footer and partner logos
`ui/AppFooter` closes the reading pages: the two university logos on a white plate (in every theme), one line on the study, the sources, and the same links as the profile menu. It never appears while logging, in the Assistant or in a battle. On expanded screens it is a navy cover in columns (partners, pages, sources) and always starts below the first screen height, so it is seen only by scrolling. Each logo links to its university's official site.
- **ΑΠΘ:** `public/partners/auth.webp`, from the official https://www.auth.gr/logo/ (trimmed and resized only).
- **ΠΑΜΑΚ:** `public/partners/uom.webp`, from the SVG on English Wikipedia. Kept as is (decision of the research team, 2026-12-30).
- Never recolour, redraw or crop a partner logo.

## Do's and Don'ts

### Do:
- **Do** put text on orange and yellow through `--color-on-primary` (ink), in every theme.
- **Do** keep one orange action per screen; when it cannot act yet, make it name what is missing and jump there.
- **Do** show foods as die-cut stickers with the group pictogram, falling back to the initial letter.
- **Do** draw anything still waiting as a recessed slot or a dashed outline.
- **Do** keep the navy cover on every header and navigation surface, and Help on the cover's right edge.
- **Do** scale every type size by `--text-scale` and keep touch targets at 44px or more.
- **Do** zero all motion through `--motion` and `--motion-slide` so reduced motion covers it.
- **Do** self-host every font and image.

### Don't:
- **Don't** use yellow for anything but Help, or magenta for anything but AI and cards.
- **Don't** use red, or any colour, to mark something missing or absent; absent is a grey outline.
- **Don't** show grams, calories, percentages, scores or streak counts.
- **Don't** use a tier colour or word for a food, a food group or a meal. Tiers belong to game cards only.
- **Don't** invent per-food sticker illustrations; none are approved.
- **Don't** use foil anywhere except a newly granted card.
- **Don't** set instructions or secondary buttons in condensed italic caps.
- **Don't** load fonts or assets from a third-party CDN.

## Assets and Provenance

- `frontend/public/favicon.svg` and `icons/favicon-48.png`: the mark in a square, with space below so its tip sits on the letters of the tab title.
- `frontend/public/logo-mark.svg`: unmodified copy of `docs/design/logo_svg.svg`.
- `frontend/public/logo-full-dark.png` (1154×320, RGBA; 2026-12-25: the mark's body spans exactly the height of the wordmark, tip level with the descenders): derived locally with PIL from `docs/design/logo_full.png` for the navy SideNav. The wordmark's alpha was computed from distance-to-white and the wordmark recoloured white; the mark was kept as is. This is a stopgap: a vector white wordmark from the designer should replace it.
- `frontend/public/fonts/*.woff2`: Google Fonts Sofia Sans v20 and Sofia Sans Extra Condensed (Italic) v6, greek and latin subsets, OFL, downloaded once and self-hosted for children's privacy.

## Open Items

- AI suggestions carry no `food_group`, so AI stickers in S08 show the initial letter until the API adds the group.
- «Διόρθωσε» on meal detail (S12β) is an open decision (ΑΠΟΦΑΣΗ).
- Copy in `[*…]` brackets awaits approval.
- Per-food sticker illustrations are not approved; the pictogram/initial sticker is the system until they are.
- Foil (`--foil`) has no shipped use yet.
