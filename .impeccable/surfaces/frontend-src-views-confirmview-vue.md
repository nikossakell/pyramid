---
version: 1
slug: "frontend-src-views-confirmview-vue"
primary_target: "frontend/src/views/ConfirmView.vue"
related_targets: ["frontend/src/views/HistoryView.vue","frontend/src/views/MealDetailView.vue","frontend/src/views/PlaceholderView.vue"]
---

# Surface brief: meal confirm (S08), history (S12), cards tab (S14) and the app shell

Mode: Operate. Build path: code-led (no image generation).

## Direction contract

THESIS: Logging is filling a sticker album. You check one food at a time, and «Σωστό» sticks the meal's stickers onto that day's page. Refuses the category's long form of rows with small segmented controls, and refuses any score, streak number or rarity.

OWN-WORLD: The navy album cover (#101C45) owns every header and the navigation. Pages are white, with recessed grey slots (#E8EBF2). Each food is a die-cut sticker: a white edge with a soft shadow, showing the group pictogram or the name's initial. Orange #FF5A1F with ink text is the one action, yellow is only for Help, magenta is for AI and cards, and foil appears only on a new card. Sofia Sans Extra Condensed 900 italic caps for names and titles, Sofia Sans for the UI.

STORY: The child sees what the AI found as a strip of stickers. For each sticker they confirm the name, pick a portion from three big tiles or tap «Δεν το έφαγα», then save. History shows each day as an album page. Nothing is judged.

FIRST VIEWPORT: S08 mobile: the navy cover holds back, the meal select, Help, the headline «ΒΡΗΚΑ ΑΥΤΑ. ΕΙΝΑΙ ΣΩΣΤΑ;» and the sticker strip, where a dot means "needs a portion". Below it: the current sticker in a 178px slot, its name at 40px, and three 92px portion tiles. The footer CTA names what is missing. Desktop: slot | details | meal list panel holding the CTA.

FORM: Kiosk sticker album (Άλμπουμ), IMPECCABLE'S PICK, 1st on my ordered list; seed:58cb2f8de91f7362. Signature interaction: the strip and the focused sticker stay in sync. The next food slides in over 240ms ease-out, and a horizontal swipe with velocity > 0.11 advances.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
