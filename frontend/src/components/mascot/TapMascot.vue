<script setup lang="ts">
// Ταπ (TapMascot): το μασκότ του PYRAMID, inline SVG + CSS (docs/mascot.md). Διακοσμητικό: aria-hidden, το νόημα είναι
// πάντα σε ορατό κείμενο δίπλα του. Χωρίς ήχο, χωρίς βιβλιοθήκη animation, χωρίς λήψη αρχείων.
// Κανόνες: το σώμα δεν αλλάζει ποτέ μέγεθος ή σχήμα · ίδια αντίδραση για κάθε φαγητό · η αδεξιότητα είναι μόνο τυχαία
// (shouldBeClumsy(rng)) · «μειωμένη κίνηση» → τελικό καρέ, χωρίς βρόχους · κάθε animation ≤ 1,5 s και σταματά με ένα
// πάτημα πάνω στον Ταπ · emotes μόνο τοπικά (καμία κλήση, κανένα audit, καμία αποθήκευση), cooldown 2 s.
// ΠΟΤΕ σε: HelpSheet (M01), μηνύματα ασφαλείας / υποστήριξης (C23), ανάκληση / λογαριασμός διαγράφηκε, οθόνες του προσωπικού (admin),
// σφάλματα εισόδου (tests/mascot.test.ts).
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { ICON_PATHS } from '@/components/ui/iconPaths'
import { TAP_YUM } from '@/lib/copy'
import { FACES, PROPS } from './tapArt'
import { blinkDelay, defaultRng, shouldBeClumsy, shouldPopBall, type Rng } from './tapRandom'
import {
  BLINK_MS, CHIP_FALL_MS, CHIP_STAGGER_MS, EMOTE_COOLDOWN_MS, EMOTE_FRAME, EMOTE_MS, EYE_FOLLOW_MAX, LID_DEG,
  LONG_PRESS_MS, LONG_PRESS_SLOP_PX, TRIPLE_TAP_WINDOW_MS, finalFrame, restFrame, tapChips, timelineFor,
  type ChipPos, type EmoteKind, type FoodGroupId, type Frame, type TapState, type Timeline,
} from './tapStates'

const props = withDefaults(defineProps<{
  state?: TapState
  groups?: FoodGroupId[]          // μόνο για save: οι διακριτές ομάδες του γεύματος, στη σειρά του καταλόγου
  size?: number
  variant?: 'full' | 'mark'       // mark: το απλό σήμα (tap-mark.svg) για 24–48 px
  rng?: Rng                       // δοκιμές: ντετερμινιστική πηγή
}>(), { state: 'idle', groups: () => [], size: 160, variant: 'full', rng: defaultRng })
const emit = defineEmits<{ done: [] }>()

const root = ref<HTMLElement | null>(null)
const reduced = ref(false)
const frame = ref<Frame>(initialFrame(props.state))
const anim = ref<string>(props.state)
const playing = ref(false)
const blinking = ref(false)
const emote = ref<{ kind: EmoteKind; ball: boolean } | null>(null)
const eye = ref({ x: 0, y: 0 })
const chips = computed(() => tapChips(props.groups))
const shadowId = `tap-bubble-shadow-${useId()}`
/** Το επιφώνημα ξεκινά πάντα με κεφαλαίο («Μιαμ»), ό,τι κι αν γράφει το copy. */
const bubbleText = TAP_YUM.charAt(0).toLocaleUpperCase('el') + TAP_YUM.slice(1)
/** One-shot: το καρέ βάσης (η κίνηση ξεκινά στο onMounted)· αλλιώς το καρέ της κατάστασης. */
function initialFrame(state: TapState): Frame {
  const t = props.variant === 'full' ? timelineFor(state, false) : null
  return t ? { ...t.base } : restFrame(state)
}

let timeline: Timeline | null = null
let timers: ReturnType<typeof setTimeout>[] = []
let blinkTimer: ReturnType<typeof setTimeout> | null = null
let emoteTimer: ReturnType<typeof setTimeout> | null = null
let longTimer: ReturnType<typeof setTimeout> | null = null
let lastEmoteAt = -Infinity
let taps: number[] = []
let down: { x: number; y: number; t: number; moved: boolean; long: boolean } | null = null
let motionQuery: MediaQueryList | null = null
let hoverQuery: MediaQueryList | null = null
let raf = 0
let playToken = 0

// ---- one-shot animations
function clearTimers(): void {
  for (const t of timers) clearTimeout(t)
  timers = []
}
function finish(): void {
  if (!timeline) return
  clearTimers()
  frame.value = finalFrame(timeline)
  timeline = null
  playing.value = false
  scheduleBlink()
  emit('done')
}
function play(state: TapState): void {
  clearTimers()
  cancelEmote()
  timeline = null
  playing.value = false
  const t = timelineFor(state, state === 'save' && shouldBeClumsy(props.rng))
  anim.value = t?.name ?? state
  if (!t || props.variant === 'mark') { frame.value = restFrame(state); scheduleBlink(); return }
  timeline = t
  if (reduced.value) { finish(); return }
  frame.value = { ...t.base }
  playing.value = true
  const my = ++playToken
  nextTick(() => {
    if (my !== playToken || timeline !== t) return       // νέα κατάσταση ή skip στο μεταξύ
    root.value?.getBoundingClientRect()                 // το καρέ βάσης υπολογίζεται πριν από την πρώτη μετάβαση
    for (const s of t.steps) timers.push(setTimeout(() => { frame.value = { ...frame.value, ...s.frame } }, s.at))
    timers.push(setTimeout(finish, t.end))
  })
}

// ---- blink (μόνο με πρόσωπο idle, 4–7 s, 120 ms)
function scheduleBlink(): void {
  if (blinkTimer) clearTimeout(blinkTimer)
  blinkTimer = null
  blinking.value = false
  if (reduced.value || props.variant === 'mark') return
  blinkTimer = setTimeout(() => {
    blinking.value = true
    blinkTimer = setTimeout(scheduleBlink, BLINK_MS)
  }, blinkDelay(props.rng))
}

// ---- emotes
function cancelEmote(): void {
  if (emoteTimer) clearTimeout(emoteTimer)
  if (longTimer) clearTimeout(longTimer)
  emoteTimer = longTimer = null
  emote.value = null
  down = null
}
function canEmote(): boolean {
  return props.variant === 'full' && !reduced.value && !playing.value
}
function trigger(kind: EmoteKind, force = false): void {
  const now = Date.now()
  if (!canEmote() || (!force && now - lastEmoteAt < EMOTE_COOLDOWN_MS)) return
  lastEmoteAt = now
  if (emoteTimer) clearTimeout(emoteTimer)
  emote.value = { kind, ball: kind === 'peek' && shouldPopBall(props.rng) }
  emoteTimer = setTimeout(() => { emote.value = null; emoteTimer = null }, EMOTE_MS[kind])
}
function onTap(): void {
  const now = Date.now()
  taps = [...taps.filter((t) => now - t <= TRIPLE_TAP_WINDOW_MS), now]
  // 3 πατήματα μέσα σε 600 ms: η κρυφή ματιά του πρώτου γίνεται ζάλη (το cooldown μετρά ξανά από εδώ)
  if (taps.length >= 3 && emote.value?.kind === 'peek') { taps = []; trigger('dizzy', true); return }
  trigger('peek')
}
function onPointerDown(e: PointerEvent): void {
  if (playing.value) { finish(); down = null; return }        // skip: τελικό καρέ αμέσως
  if (!canEmote()) return
  down = { x: e.clientX, y: e.clientY, t: Date.now(), moved: false, long: false }
  if (e.pointerType === 'touch') {
    longTimer = setTimeout(() => {
      longTimer = null
      if (down && !down.moved) { down.long = true; trigger('shh') }
    }, LONG_PRESS_MS)
  }
}
function onPointerMove(e: PointerEvent): void {
  if (!down || down.moved) return
  if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > LONG_PRESS_SLOP_PX) {
    down.moved = true
    if (longTimer) { clearTimeout(longTimer); longTimer = null }
  }
}
function onPointerUp(): void {
  if (longTimer) { clearTimeout(longTimer); longTimer = null }
  const d = down
  down = null
  if (!d || d.moved || d.long || Date.now() - d.t >= LONG_PRESS_MS) return
  onTap()
}
function onPointerCancel(): void {
  if (longTimer) { clearTimeout(longTimer); longTimer = null }
  down = null
}

// ---- τα μάτια ακολουθούν τον δείκτη (μόνο συσκευές με hover· παθητικός ακροατής, δεν πιάνει κλικ)
function onWindowPointer(e: PointerEvent): void {
  if (e.pointerType === 'touch' || raf) return
  const x = e.clientX, y = e.clientY
  raf = requestAnimationFrame(() => {
    raf = 0
    const r = root.value?.getBoundingClientRect()
    if (!r || !r.width) return
    const dx = x - (r.left + r.width / 2), dy = y - (r.top + r.height / 2)
    const dist = Math.hypot(dx, dy) || 1
    const k = (EYE_FOLLOW_MAX * Math.min(1, dist / 240)) / dist
    const clamp = (v: number) => Math.max(-EYE_FOLLOW_MAX, Math.min(EYE_FOLLOW_MAX, Math.round(v * 10) / 10))
    eye.value = { x: clamp(dx * k), y: clamp(dy * k) }
  })
}
function followOn(): boolean {
  return props.variant === 'full' && !reduced.value && !!hoverQuery?.matches && typeof requestAnimationFrame === 'function'
}
function syncFollow(): void {
  window.removeEventListener('pointermove', onWindowPointer)
  if (followOn()) window.addEventListener('pointermove', onWindowPointer, { passive: true })
  else eye.value = { x: 0, y: 0 }
}

function onMotionChange(e: MediaQueryListEvent | MediaQueryList): void {
  reduced.value = e.matches
  if (reduced.value) { cancelEmote(); if (playing.value) finish() }
  scheduleBlink()
  syncFollow()
}

onMounted(() => {
  motionQuery = window.matchMedia?.('(prefers-reduced-motion: reduce)') ?? null
  hoverQuery = window.matchMedia?.('(hover: hover)') ?? null
  reduced.value = !!motionQuery?.matches
  motionQuery?.addEventListener?.('change', onMotionChange)
  syncFollow()
  play(props.state)
})
watch(() => props.state, (s) => play(s))
onBeforeUnmount(() => {
  clearTimers()
  cancelEmote()
  if (blinkTimer) clearTimeout(blinkTimer)
  if (raf) cancelAnimationFrame(raf)
  motionQuery?.removeEventListener?.('change', onMotionChange)
  window.removeEventListener('pointermove', onWindowPointer)
})

/** DevPanel (μόνο ανάπτυξη): εμφανίζει ένα emote χωρίς cooldown. */
defineExpose({ emote: (kind: EmoteKind) => trigger(kind, true) })

// ---- ό,τι δείχνεται
const shown = computed<Frame>(() => (emote.value ? { ...frame.value, ...EMOTE_FRAME[emote.value.kind] } : frame.value))
const faceId = computed(() => {
  const f = shown.value.face
  if (f === 'look-right') return 'idle'
  return f === 'idle' && blinking.value && !playing.value ? 'blink' : f
})
const faceShift = computed(() => {
  if (shown.value.face === 'look-right') return { x: EYE_FOLLOW_MAX, y: 0 }
  return faceId.value === 'idle' || faceId.value === 'blink' ? eye.value : { x: 0, y: 0 }
})
const LID_EASE = { out: 'cubic-bezier(0.23, 1, 0.32, 1)', bounce: 'cubic-bezier(0.34, 1.56, 0.64, 1)', quick: 'cubic-bezier(0.55, 0, 1, 0.45)' }
const lidStyle = computed(() => ({
  transform: `rotate(${LID_DEG[shown.value.lid]}deg)`,
  transition: reduced.value ? 'none' : `transform ${shown.value.lidMs}ms ${LID_EASE[shown.value.lidEase]}`,
}))
const loop = computed(() => (reduced.value || playing.value || emote.value ? null : props.state === 'empty' ? 'breathe' : props.state === 'waiting' ? 'rummage' : null))

const REST_AT = [[98, 62], [138, 50], [118, 40]] as const
function chipStyle(i: number): Record<string, string> {
  const n = chips.value.length
  const isStray = shown.value.stray !== null && i === n - 1
  const pos: ChipPos = isStray ? shown.value.stray! : shown.value.chips
  const [rx, ry] = REST_AT[i]
  const order = isStray ? 0 : i
  const at = pos === 'in' ? [isStray ? 118 : rx, 100] : pos === 'out' ? [178, 160] : [rx, ry]
  const visible = pos === 'rest' || pos === 'out'
  let transition = 'none'
  if (!reduced.value) {
    if (pos === 'rest') transition = 'opacity 200ms ease-out'
    else if (pos === 'in') {
      const ms = isStray ? 300 : CHIP_FALL_MS
      const delay = isStray ? 0 : order * CHIP_STAGGER_MS
      transition = `transform ${ms}ms cubic-bezier(0.55, 0, 1, 0.45) ${delay}ms, opacity ${ms}ms ease-in ${delay}ms`
    } else if (pos === 'out') transition = 'transform 250ms cubic-bezier(0.34, 1.56, 0.64, 1)'
  }
  return { transform: `translate(${at[0]}px, ${at[1]}px)`, opacity: visible ? '1' : '0', transition }
}
</script>

<template>
  <div ref="root" class="tap" :class="[`tap--${variant}`, loop && `tap--${loop}`, emote && `tap--emote-${emote.kind}`, { 'tap--reduced': reduced }]"
       :style="{ width: `${size}px`, height: `${size}px` }" data-tap :data-state="state" :data-anim="anim" :data-face="faceId"
       :data-lid="shown.lid" :data-emote="emote?.kind ?? ''"
       @pointerdown="variant === 'full' && onPointerDown($event)" @pointermove="onPointerMove" @pointerup="onPointerUp"
       @pointercancel="onPointerCancel" @pointerleave="onPointerCancel" @contextmenu="variant === 'full' && $event.preventDefault()">
    <!-- σήμα 24–48 px (tap-mark.svg) -->
    <svg v-if="variant === 'mark'" viewBox="0 0 48 48" width="100%" height="100%" aria-hidden="true" focusable="false">
      <rect class="tap-body-fill" x="7" y="20" width="34" height="23" rx="7" />
      <g class="tap-mark-lid"><rect class="tap-lid-fill" x="5" y="13" width="38" height="9" rx="4.5" /></g>
      <g class="tap-ink" :transform="state === 'waiting' ? 'translate(0 1.5)' : undefined">
        <ellipse cx="19" cy="31" rx="2.6" ry="3.6" fill="currentColor" />
        <ellipse cx="29" cy="31" rx="2.6" ry="3.6" fill="currentColor" />
        <path d="M21.5 37 q2.5 2 5 0" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
      </g>
    </svg>

    <!-- ολόκληρος Ταπ (tap-base.svg + tap-faces.svg + tap-props.svg) -->
    <svg v-else viewBox="0 0 200 200" width="100%" height="100%" aria-hidden="true" focusable="false" overflow="visible">
      <ellipse class="tap-shadow" cx="100" cy="183" rx="62" ry="7" fill="#000" opacity="0.28" />
      <g class="tap-figure">
        <g class="tap-inner" :style="{ opacity: shown.lid === 'closed' ? 0 : 1 }">
          <rect x="38" y="80" width="124" height="18" rx="9" fill="#1A2350" />
        </g>
        <!-- κάρτα (M03) και μπάλα (σπάνιο emote) βγαίνουν από μέσα: πίσω από το σώμα -->
        <g v-if="shown.prop === 'card'" class="tap-prop tap-card" :class="{ 'tap-card--out': shown.propOut }">
          <svg x="112" y="84" width="36" height="47" :viewBox="`0 0 ${PROPS.card.w} ${PROPS.card.h}`" class="tap-ink" v-html="PROPS.card.art" />
        </g>
        <g v-if="emote?.ball" class="tap-prop tap-ball">
          <svg x="86" y="66" width="28" height="28" :viewBox="`0 0 ${PROPS.ball.w} ${PROPS.ball.h}`" class="tap-ink" v-html="PROPS.ball.art" />
        </g>
        <g class="tap-body">
          <rect class="tap-body-fill" x="32" y="84" width="136" height="92" rx="24" />
          <rect x="46" y="98" width="9" height="42" rx="4.5" fill="#fff" opacity="0.75" />
        </g>
        <g class="tap-face tap-ink" :transform="`translate(${faceShift.x} ${faceShift.y})`" v-html="FACES[faceId]" />
        <g class="tap-lid" :style="lidStyle">
          <rect class="tap-lid-fill" x="84" y="56" width="32" height="12" rx="6" stroke-width="5" />
          <rect class="tap-lid-fill" x="18" y="76" width="16" height="28" rx="6" stroke-width="5" />
          <rect class="tap-lid-fill" x="166" y="76" width="16" height="28" rx="6" stroke-width="5" />
          <rect class="tap-lid-fill" x="24" y="64" width="152" height="26" rx="13" stroke-width="6" />
          <rect x="40" y="70" width="40" height="5" rx="2.5" fill="#fff" opacity="0.55" />
        </g>
        <g v-if="shown.prop === 'hand'" class="tap-prop tap-hand" :class="{ 'tap-hand--wave': shown.wave && !reduced }">
          <svg x="164" y="102" width="30" height="30" :viewBox="`0 0 ${PROPS.hand.w} ${PROPS.hand.h}`" class="tap-ink" v-html="PROPS.hand.art" />
        </g>
        <!-- υποδοχή φαγητού: πάνω από το καπάκι. Έως 3 εικονίδια ομάδων (τα υπάρχοντα εικονίδια κατηγοριών) -->
        <g class="tap-food-slot">
          <g v-for="(code, i) in chips" :key="code" class="tap-chip" :data-group="code" :style="chipStyle(i)">
            <circle r="15" class="tap-chip-fill" stroke-width="3" />
            <path :d="ICON_PATHS[code] ?? ICON_PATHS.leaf" transform="translate(-9 -9) scale(0.75)" fill="none" stroke="#fff"
                  stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
          </g>
        </g>
      </g>
      <g v-if="shown.prop === 'zzz'" class="tap-prop">
        <svg x="140" y="16" width="40" height="40" :viewBox="`0 0 ${PROPS.zzz.w} ${PROPS.zzz.h}`" v-html="PROPS.zzz.art" />
      </g>
      <g v-if="shown.prop === 'wifi-off'" class="tap-prop tap-ink" transform="rotate(180 100 28)">
        <svg x="80" y="8" width="40" height="40" :viewBox="`0 0 ${PROPS['wifi-off'].w} ${PROPS['wifi-off'].h}`" v-html="PROPS['wifi-off'].art" />
      </g>
      <!-- συννεφάκι ομιλίας: χωρίς περίγραμμα, απαλή σκιά, ουρά προς τον Ταπ· «σκάει» από την άκρη της ουράς -->
      <g class="tap-bubble tap-ink" :class="{ 'tap-bubble--on': shown.bubble }" :style="{ opacity: shown.bubble ? 1 : 0 }">
        <defs>
          <filter :id="shadowId" x="-20%" y="-30%" width="140%" height="170%">
            <feDropShadow dx="0" dy="2" stdDeviation="2.2" flood-color="#0d1220" flood-opacity="0.22" />
          </filter>
        </defs>
        <g :filter="`url(#${shadowId})`" fill="#fff">
          <rect x="128" y="13" width="56" height="22" rx="11" />
          <circle cx="141" cy="15" r="9" />
          <circle cx="157" cy="12" r="10.5" />
          <circle cx="173" cy="15" r="9" />
          <circle cx="132" cy="25" r="8.5" />
          <circle cx="182" cy="25" r="8.5" />
          <circle cx="148" cy="32" r="7" />
          <circle cx="167" cy="32" r="7" />
          <path d="M137 31 Q133 41 122 47 Q139 45 150 35 Z" />
        </g>
        <text x="157" y="29" text-anchor="middle" font-size="15" font-weight="800" fill="currentColor">{{ bubbleText }}</text>
      </g>
    </svg>
  </div>
</template>

<style>
/* Χωρίς scoped: το περιεχόμενο των v-html (πρόσωπα, props) χρειάζεται τους ίδιους κανόνες. Όλα κάτω από το .tap */
.tap { position: relative; flex: none; display: inline-block; line-height: 0; user-select: none; -webkit-user-select: none;
  -webkit-touch-callout: none; -webkit-tap-highlight-color: transparent; touch-action: manipulation; }
.tap--mark { pointer-events: none; }
.tap svg { display: block; overflow: visible; }
.tap-ink { color: var(--tap-ink); }
.tap .tap-body-fill { fill: var(--tap-body); stroke: var(--tap-ink); stroke-width: 6px; }
.tap--mark .tap-body-fill, .tap--mark .tap-lid-fill { stroke-width: 3px; }
.tap .tap-lid-fill { fill: var(--tap-lid); stroke: var(--tap-ink); }
.tap .tap-chip-fill { fill: var(--tap-chip); stroke: var(--tap-ink); }
.tap-lid { transform-box: view-box; transform-origin: 30px 88px; }
.tap-inner { transition: opacity 120ms ease-out; }
/* συννεφάκι: σβήνει γρήγορα, εμφανίζεται με ελαφρύ «ελατήριο» γύρω από την άκρη της ουράς (122, 47)· χωρίς scale */
.tap-bubble { transform-box: view-box; transform-origin: 122px 47px; transform: translate(-8px, 10px) rotate(-14deg);
  transition: opacity 140ms ease-in, transform 160ms ease-in; }
.tap-bubble--on { transform: none; transition: opacity 180ms ease-out, transform 420ms cubic-bezier(0.34, 1.56, 0.64, 1); }
.tap-figure { transform-box: view-box; transform-origin: 100px 176px; }
.tap-card svg { transition: transform 600ms cubic-bezier(0.23, 1, 0.32, 1); }
.tap-card--out svg { transform: translateY(-78px); }
.tap-hand { transform-box: view-box; transform-origin: 168px 130px; }
.tap-hand--wave { animation: tap-wave 900ms ease-in-out 1; }
.tap-ball { animation: tap-ball 600ms cubic-bezier(0.23, 1, 0.32, 1) 1 both; }
.tap-mark-lid { transform-box: view-box; transform-origin: 5px 22px; }
/* βρόχοι: μόνο μετακίνηση / περιστροφή, ποτέ αλλαγή μεγέθους του σώματος */
.tap--breathe .tap-figure { animation: tap-breathe 3s ease-in-out infinite; }
.tap--rummage .tap-lid { animation: tap-rummage 800ms ease-in-out infinite alternate; }
.tap--mark.tap--rummage .tap-mark-lid { animation: tap-rummage-mark 800ms ease-in-out infinite alternate; }
.tap--emote-dizzy .tap-figure { animation: tap-wobble 300ms ease-in-out 3; }
@keyframes tap-breathe { 0%, 100% { transform: translateY(2px); } 50% { transform: translateY(-2px); } }
@keyframes tap-rummage { from { transform: rotate(-8deg); } to { transform: rotate(-16deg); } }
@keyframes tap-rummage-mark { from { transform: rotate(-4deg); } to { transform: rotate(-10deg); } }
@keyframes tap-wobble { 0%, 100% { transform: rotate(0deg); } 25% { transform: rotate(-4deg); } 75% { transform: rotate(4deg); } }
@keyframes tap-wave { 0%, 100% { transform: rotate(0deg); } 25% { transform: rotate(-25deg); } 50% { transform: rotate(12deg); } 75% { transform: rotate(-20deg); } }
@keyframes tap-ball { 0% { transform: translateY(0); opacity: 0; } 20% { opacity: 1; } 55% { transform: translateY(-58px); } 100% { transform: translateY(-40px); opacity: 1; } }
.tap--reduced *, .tap--reduced { animation: none !important; transition: none !important; }
@media (prefers-reduced-motion: reduce) { .tap *, .tap { animation: none !important; transition: none !important; } }
</style>
