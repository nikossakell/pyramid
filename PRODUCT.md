# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Children and adolescents aged 10–16 who train at Greek sports academies, enrolled in a 12-week pilot randomised controlled trial. They log their own meals on their phones, several times a day, usually right after eating (at home, at school, after training). Secondary audiences: the on-call researcher (admin console) and the dietitian who approves content. Everything the child sees is in Greek, second person singular, with vocabulary simple enough for a 10-year-old.

## Product Purpose

PYRAMID (Privacy-preserving Youth-oriented Reward-based AI Monitoring of Intake and Diet) helps young athletes notice what food groups they eat and keep a regular logging habit. Success for the study means children log regularly and honestly over 12 weeks; success for the child means logging feels quick, respectful and a little rewarding, never judged.

## Positioning

Meal logging that never tells a child how much is too much. The AI suggests, the child confirms; facts come from food-composition tables and code, not from the model. Feedback is about food groups and variety, and rewards follow regularity and variety only.

## Operating Context

Mobile PWA (Vue 3), installed on the child's phone; also usable at tablet and desktop widths. Logging by photo (screened in browser and on the university server, analysed in memory, never stored), by search, or by free Greek text. Every suggestion passes through a confirmation screen (S08). History (S12) shows past days and meals. Collectible food cards (S14) are granted nightly by the backend, once a day; a card game against the computer is planned. Offline queueing exists. Researchers handle safety alerts in a separate admin console.

## Capabilities and Constraints

- R1: no number for nutrients, calories, weight, grams or percentages is ever shown to the child.
- R2: no diet language and no "good/bad food" framing.
- R5: nothing is saved without the child pressing "Σωστό".
- R6: text or search logging is always available as an alternative.
- R7: the Help button (support lines) is on every child screen.
- R10: no leaderboards, no comparison with other children; the game is only against the computer.
- Cards reward logging and variety, never eating less. No card is "better" because a food is lighter. Game cards have a fixed tier (starter, uncommon, rare, epic) that shows only how hard the card is to get, and the game's guide says so (user decision, 2026-12-25).
- No portion estimation model exists: the child picks Μικρή / Μεσαία / Μεγάλη.
- Food groups come from the server (draft, dietitian approval): Φρούτα, Λαχανικά, Όσπρια, Δημητριακά ολικής, Γαλακτοκομικά, Ψάρι, Ξηροί καρποί, Κρέας, Αυγά.
- Copy that still needs approval is written as [*text in brackets with asterisk].
- Design markers in specs: ΚΡΑΤΑ (keep), ΑΛΛΑΞΕ (change), ΑΠΟΦΑΣΗ (pending decision).

## Brand Commitments

- Name: PYRAMID, written "pyramid" in the wordmark.
- Logo: an inverted pyramid shaped like a fruit with stem and leaf, five horizontal bands (orange, coral, purple-magenta, amber, yellow). Sources: `docs/design/logo_svg.svg` (mark), `docs/design/logo.png`, `docs/design/logo_full.png` (mark + wordmark). Preserve unaltered.
- Semantic colour roles are fixed; exact hues may be retuned within each family: orange = primary action (black text on it), yellow = Help only, magenta = cards and the "AI suggestion" label, green = food group present, warm grey = absent / neutral. Absent groups are never red.
- Voice: warm, plain, non-judgmental Greek; second person singular.

## Evidence on Hand

- Functional specs for all screens: `docs/design/*.dc.html` (S01–S21, components C01–C30, modals M01–M07, admin A01–A04) and `docs/design/mockups_delta.md`.
- Card game: `docs/game/PLAN.md`, `docs/game/README.md` (copy not yet approved).
- 194 foods in the food table; 27 of them have a game card. Game texts are not approved and must not be presented as approved.

## Product Principles

1. The child is the authority on what they ate; the AI only proposes.
2. Never judge: neutral language, no red for missing things, no "less is better".
3. Reward showing up and trying variety, not outcomes.
4. Always leave a non-photo path open.
5. Privacy is visible and honest: say what happens to photos in plain words.

## Accessibility & Inclusion

Users aged 10–16, varied reading levels. Touch targets ≥ 44 px, text scaling (1 / 1.125 / 1.25), reduced-motion support, light and dark themes, WCAG AA contrast.
