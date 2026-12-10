<script setup lang="ts">
// S06 Κάμερα (ΚΡΑΤΑ): ζωντανή προεπισκόπηση με getUserMedia, χωρίς γκαλερί, χωρίς αποθήκευση εικόνας. Λήψη → παγωμένο
// καρέ → τετράγωνο ≤ 448 px → face gate → food gate στη συσκευή → (αν περάσουν) JPEG του ίδιου τετραγώνου, Blob στη
// μνήμη → S07. Πρόσωπο: M05 με FACE_REJECT_COPY· όχι φαγητό: M05. Και στα δύο τίποτα δεν στέλνεται (άρα δεν μετρά στις
// αναστολές) και το τετράγωνο μηδενίζεται. Χωρίς έτοιμα face gate ΚΑΙ food gate η κάμερα δεν ανοίγει (delta §2). β: άδεια αρνήθηκε ή καμία συσκευή → «Γράψε» / «Ψάξε». γ: ήπια
// υπόδειξη για σκοτάδι. Η ροή της κάμερας σταματά σε κάθε έξοδο από την οθόνη.
// expanded: viewfinder τετράγωνο έως 640 px στο κέντρο, οδηγίες σε πάνελ δεξιά, κουμπί λήψης κάτω από το viewfinder,
// πλήκτρο Space = λήψη. Στον υπολογιστή (ποντίκι) υπάρχει και ανέβασμα αρχείου (?from=file από το S05, ή σύρσιμο στο
// πλαίσιο): το αρχείο γίνεται το ίδιο τετράγωνο ≤ 448 px και περνά τα ίδια face → food gates πριν σταλεί. Στο κινητό όχι.
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import AppButton from '@/components/ui/AppButton.vue'
import Icon from '@/components/ui/Icon.vue'
import NotFoodDetected from '@/components/modals/NotFoodDetected.vue'
import { CAMERA_LOADING_COPY, PHOTO_UNAVAILABLE_COPY } from '@/lib/copy'
import { faceStatus, hasFace, loadFaceGate } from '@/ml/faceGate'
import { gateStatus, loadFoodGate, mayBeFood } from '@/ml/foodGate'
import { captureSquare, encodeSquare, frameBrightness, releaseCanvas } from '@/ml/imagePrep'
import { useLogStore } from '@/stores/log'
import { useUiStore } from '@/stores/ui'
import { useDiagnosticsStore } from '@/stores/diagnostics'
import { isDesktopPointer } from '@/composables/useBreakpoint'

const route = useRoute()
const router = useRouter()
const log = useLogStore()
const ui = useUiStore()
const diag = useDiagnosticsStore()
const desktop = isDesktopPointer()
const mode = ref<'live' | 'file'>(desktop && (route.query.from === 'file' || log.upload !== null) ? 'file' : 'live')
const fileInput = ref<HTMLInputElement | null>(null)
const preview = ref<string | null>(null)              // object URL του αρχείου, μόνο για προβολή· ανακαλείται στην έξοδο
const checking = ref(false)
const dragging = ref(false)
const video = ref<HTMLVideoElement | null>(null)
const denied = ref(false)
const ready = ref(false)
const dark = ref(false)
const flash = ref(false)
const busy = ref(false)
const rejected = ref(false)
const faceRejected = ref(false)
const statuses = computed(() => [gateStatus.value, faceStatus.value])
const preparing = computed(() => statuses.value.some((s) => s === 'idle' || s === 'loading'))
const unavailable = computed(() => statuses.value.some((s) => s === 'retry' || s === 'failed'))
let active = true                              // false μόλις το παιδί φύγει: τίποτα δεν στέλνεται μετά
let stream: MediaStream | null = null
let brightnessTimer: ReturnType<typeof setInterval> | null = null
const sample = document.createElement('canvas')

async function startCamera(): Promise<void> {
  if (!navigator.mediaDevices?.getUserMedia) { denied.value = true; return }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 1280 } }, audio: false })
    if (!active) { stopCamera(); return }      // έφυγε όσο περίμενε η άδεια: η κάμερα κλείνει
    if (video.value) {
      video.value.srcObject = stream
      await video.value.play()
      ready.value = true
      brightnessTimer = setInterval(() => {
        const b = video.value ? frameBrightness(video.value, sample) : null
        if (b !== null) dark.value = b < 48
      }, 1200)
    }
  } catch {
    denied.value = true                        // NotAllowedError, NotFoundError κ.λπ.: ίδια οθόνη, χωρίς τεχνικούς όρους
  }
}

function stopCamera(): void {
  if (brightnessTimer) clearInterval(brightnessTimer)
  brightnessTimer = null
  stream?.getTracks().forEach((t) => t.stop())
  stream = null
  if (video.value) video.value.srcObject = null
  ready.value = false
}

/** Ίδια διαδρομή για καρέ και αρχείο: τετράγωνο → face gate → food gate → JPEG → S07. */
async function check(source: HTMLVideoElement | Blob): Promise<void> {
  let square: HTMLCanvasElement | null = null
  try {
    square = await captureSquare(source)
    if (await hasFace(square)) { faceRejected.value = true; diag.device('face', 'rejected'); return }   // ΠΡΙΝ το food gate· busy μένει true
    diag.device('face', 'passed')
    if (!(await mayBeFood(square))) { rejected.value = true; diag.device('food_gate', 'rejected'); return }   // busy μένει true μέχρι το «Δοκίμασε ξανά»
    diag.device('food_gate', 'passed')
    const blob = await encodeSquare(square)
    if (!active) return
    log.setImage(blob)
    stopCamera()
    router.replace({ name: 'analysis' })
  } catch (e) {
    busy.value = false
    diag.device('pipeline', 'error', unavailable.value ? `gates συσκευής: food ${gateStatus.value}, face ${faceStatus.value}` : (e as Error)?.message)
    if (unavailable.value) stopCamera()
    else if (mode.value === 'file') ui.toast('Δεν άνοιξε αυτό το αρχείο. Διάλεξε μια φωτογραφία (JPG ή PNG).', 'info')
  } finally {
    if (square) releaseCanvas(square)
  }
}

async function shoot(): Promise<void> {
  if (mode.value !== 'live' || !video.value || !ready.value || busy.value) return
  busy.value = true
  flash.value = true
  setTimeout(() => { flash.value = false }, 180)
  await check(video.value)
}

function setPreview(file: File | null): void {
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = file ? URL.createObjectURL(file) : null
}

/** Αρχείο (desktop): περιμένει τα gates, μετά ο ίδιος έλεγχος με τη λήψη. Τίποτα δεν στέλνεται αν δεν περάσει. */
async function useFile(file: File): Promise<void> {
  if (busy.value) return
  if (file.type && !file.type.startsWith('image/')) { ui.toast('Διάλεξε μια φωτογραφία (JPG ή PNG).', 'info'); return }
  setPreview(file)
  busy.value = true
  checking.value = true
  try { await loadFoodGate(); await loadFaceGate() } catch { checking.value = false; diag.device('pipeline', 'error', `gates συσκευής: food ${gateStatus.value}, face ${faceStatus.value}`); return }   // → «δεν είναι διαθέσιμη»
  if (!active) return
  await check(file)
  checking.value = false
}
function pickFile(): void { fileInput.value?.click() }
function onFile(e: Event): void {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) useFile(file)
}
function onDrop(e: DragEvent): void {
  dragging.value = false
  if (mode.value !== 'file') return
  const file = e.dataTransfer?.files?.[0]
  if (file) useFile(file)
}
async function toLive(): Promise<void> {
  mode.value = 'live'
  setPreview(null)
  denied.value = false
  await nextTick()                                     // το <video> υπάρχει μόνο σε mode live
  if (active) await startCamera()
}
function toFile(): void {
  stopCamera()
  denied.value = false
  mode.value = 'file'
  pickFile()
}

function retry(): void {
  rejected.value = false
  faceRejected.value = false
  busy.value = false
  if (mode.value === 'file') { setPreview(null); pickFile() }   // το κλικ στο «Δοκίμασε ξανά» ανοίγει ξανά την επιλογή
}

async function start(): Promise<void> {
  const file = log.upload
  log.setUpload(null)
  if (mode.value === 'file') {
    if (file) await useFile(file)
    else { try { await loadFoodGate(); await loadFaceGate() } catch { /* → «δεν είναι διαθέσιμη» */ } }
    return
  }
  try { await loadFoodGate(); await loadFaceGate() } catch { return }  // retry / failed → «Η φωτογραφία δεν είναι διαθέσιμη τώρα»
  if (active) await startCamera()
}

/** Space = λήψη (desktop), εκτός αν η εστίαση είναι σε κουμπί ή σύνδεσμο (εκεί το Space τα ενεργοποιεί ήδη). */
function onKey(e: KeyboardEvent): void {
  if (e.key !== ' ' || e.repeat) return
  const t = e.target as HTMLElement | null
  if (t && (t.tagName === 'BUTTON' || t.tagName === 'A' || t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) return
  e.preventDefault()
  shoot()
}

onMounted(() => { start(); document.addEventListener('keydown', onKey) })
onBeforeUnmount(() => { active = false; stopCamera(); setPreview(null); log.setUpload(null); document.removeEventListener('keydown', onKey) })
</script>

<template>
  <div class="screen screen--dark">
    <TopBar title="Φωτογραφία" back tone="dark" :avatar="false" back-to="/log" />

    <div v-if="!denied && !unavailable" class="cam">
      <div class="stage">
        <main class="view">
          <span class="hint">Μόνο το πιάτο, χωρίς πρόσωπα</span>
          <div v-if="mode === 'file'" class="frame frame--file" :class="{ 'frame--drag': dragging }"
               @dragover.prevent="dragging = true" @dragleave="dragging = false" @drop.prevent="onDrop">
            <img v-if="preview" :src="preview" alt="Η φωτογραφία που διάλεξες" class="video" />
            <button v-else type="button" class="drop" @click="pickFile">
              <Icon name="camera" :size="40" :stroke="1.6" />
              <span class="drop__t">Διάλεξε μια φωτογραφία</span>
              <span class="drop__s">ή σύρε την εδώ</span>
            </button>
            <span class="corner c1" /><span class="corner c2" /><span class="corner c3" /><span class="corner c4" />
          </div>
          <div v-else class="frame">
            <video ref="video" class="video" playsinline muted autoplay />
            <span class="corner c1" /><span class="corner c2" /><span class="corner c3" /><span class="corner c4" />
            <span v-if="flash" class="flash" aria-hidden="true" />
          </div>
          <span v-if="checking" class="status" role="status">Ελέγχω τη φωτογραφία… [*προς έγκριση]</span>
          <span v-else-if="mode === 'file'" class="caption">Το πιάτο στο κέντρο της φωτογραφίας</span>
          <span v-else-if="preparing" class="status" role="status">{{ CAMERA_LOADING_COPY }} [*προς έγκριση]</span>
          <span v-else-if="dark" class="status" role="status"><Icon name="info" :size="18" />Λίγο σκοτεινά. Δοκίμασε πιο κοντά στο φως.</span>
          <span v-else class="caption">Βάλε το πιάτο μέσα στο πλαίσιο</span>
        </main>
        <footer class="controls">
          <AppButton v-if="mode === 'file'" class="pick" :block="false" :disabled="busy" @click="pickFile">{{ preview ? 'Άλλη φωτογραφία' : 'Διάλεξε φωτογραφία' }}</AppButton>
          <button v-else type="button" class="shutter" aria-label="Λήψη φωτογραφίας" :disabled="!ready || busy" @click="shoot"><span class="shutter__in" /></button>
          <div class="links">
            <button v-if="desktop && mode === 'live'" type="button" class="link" @click="toFile">Ανέβασε αρχείο</button>
            <button v-if="desktop && mode === 'file'" type="button" class="link" :disabled="busy" @click="toLive">Με την κάμερα</button>
            <button type="button" class="link" @click="router.replace({ name: 'text' })">Γράψε αντί για φωτογραφία</button>
          </div>
        </footer>
      </div>
      <!-- expanded μόνο: οδηγίες δίπλα στο viewfinder -->
      <aside class="guide" aria-label="Οδηγίες φωτογραφίας">
        <h2 class="t-heading">Πώς να τη βγάλεις</h2>
        <ul class="tips">
          <li><span class="tipico"><Icon name="camera" :size="22" /></span><span>Βάλε ολόκληρο το πιάτο μέσα στο πλαίσιο.</span></li>
          <li><span class="tipico"><Icon name="user" :size="22" /></span><span>Μόνο το φαγητό, χωρίς πρόσωπα.</span></li>
          <li><span class="tipico"><Icon name="info" :size="22" /></span><span>Αν είναι σκοτεινά, πήγαινε πιο κοντά στο φως.</span></li>
        </ul>
        <p class="t-label guide__key">{{ mode === 'file' ? 'Διάλεξε ή σύρε στο πλαίσιο μια φωτογραφία του πιάτου.' : 'Πάτα το κουμπί ή το πλήκτρο Space για λήψη.' }}</p>
      </aside>
    </div>

    <template v-else>
      <main class="deniedbody">
        <Icon name="camera" :size="48" :stroke="1.6" />
        <p v-if="unavailable" class="t-body">{{ PHOTO_UNAVAILABLE_COPY }} [*προς έγκριση]</p>
        <h2 v-if="!unavailable" class="t-title">Δεν έχω πρόσβαση στην κάμερα</h2>
        <p v-if="!unavailable" class="t-body">Δεν πειράζει. Γράψε ή ψάξε τι έφαγες. Αν θες, μπορείς να δώσεις άδεια από τις ρυθμίσεις του browser.</p>
      </main>
      <footer class="screen__footer darkfooter">
        <AppButton v-if="desktop && !unavailable" @click="toFile">Ανέβασε φωτογραφία</AppButton>
        <AppButton @click="router.replace({ name: 'text' })">Γράψε τι έφαγες</AppButton>
        <AppButton variant="secondary" class="whitebtn" @click="router.replace({ name: 'search' })">Ψάξε φαγητό</AppButton>
      </footer>
    </template>

    <input v-if="desktop" ref="fileInput" type="file" accept="image/*" class="visually-hidden" tabindex="-1" aria-hidden="true" @change="onFile" />
    <NotFoodDetected :open="rejected || faceRejected" :face="faceRejected" @retry="retry" @text="router.replace({ name: 'text' })" />
  </div>
</template>

<style scoped>
/* compact/medium: οι wrappers δεν αλλάζουν τη διάταξη· ο οδηγός δεν εμφανίζεται */
.cam, .stage { display: contents; }
.guide { display: none; }
.view { flex: 1; min-height: 0; background: var(--color-camera-bg); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 22px; padding: 16px; }
.hint { background: rgba(0, 0, 0, 0.72); color: #fff; font-size: calc(15px * var(--text-scale)); font-weight: 600; border-radius: 999px; padding: 8px 16px; }
.frame { position: relative; width: min(290px, 80vw); aspect-ratio: 1; display: flex; align-items: center; justify-content: center; }
/* Τετράγωνο χωρίς στρογγύλεμα: object-fit cover = η ίδια κεντρική περικοπή με το captureSquare (φαίνεται ό,τι στέλνεται) */
.video { width: 100%; height: 100%; object-fit: cover; background: #3a3733; }
.corner { position: absolute; width: 44px; height: 44px; border: 3px solid #fff; }
.c1 { top: 0; left: 0; border-right: 0; border-bottom: 0; border-top-left-radius: 14px; }
.c2 { top: 0; right: 0; border-left: 0; border-bottom: 0; border-top-right-radius: 14px; }
.c3 { bottom: 0; left: 0; border-right: 0; border-top: 0; border-bottom-left-radius: 14px; }
.c4 { bottom: 0; right: 0; border-left: 0; border-top: 0; border-bottom-right-radius: 14px; }
.frame--file { border-radius: 28px; }
.frame--drag { outline: 3px dashed var(--color-primary); outline-offset: 6px; }
.drop { width: 100%; height: 100%; border: 0; border-radius: 20px; background: rgba(255, 255, 255, 0.06); color: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; cursor: pointer; }
@media (hover: hover) { .drop:hover { background: rgba(255, 255, 255, 0.12); } }
.drop__t { font-weight: 700; font-size: calc(17px * var(--text-scale)); }
.drop__s { color: var(--color-on-navy-muted); font-size: calc(14px * var(--text-scale)); }
.links { display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 20px; }
.pick { min-width: 240px; }
.flash { position: absolute; inset: 0; background: rgba(255, 255, 255, 0.35); }
.caption { color: #fff; font-size: calc(14px * var(--text-scale)); }
.status { background: #fff; color: #000; font-size: calc(15px * var(--text-scale)); font-weight: 600; border-radius: 14px; padding: 10px 16px; display: inline-flex; align-items: center; gap: 10px; }
.controls { height: calc(196px + var(--safe-bottom)); padding-bottom: var(--safe-bottom); background: #000; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; flex: none; }
.shutter { width: 78px; height: 78px; border-radius: 999px; border: 5px solid #fff; padding: 5px; background: transparent; }
.shutter:disabled { opacity: 0.5; }
.shutter__in { display: block; width: 100%; height: 100%; border-radius: 999px; background: #fff; }
.shutter:active .shutter__in { background: var(--color-primary); }
.link { background: transparent; border: 0; color: #fff; font-weight: 600; font-size: calc(16px * var(--text-scale)); min-height: 44px; }
.deniedbody { flex: 1; background: var(--color-camera-bg); color: #fff; display: flex; flex-direction: column; justify-content: center; gap: 18px; padding: 28px; }
.darkfooter { background: #000; padding-top: 20px; }
.whitebtn { color: #fff; border-color: #fff; background: transparent; }

/* expanded: viewfinder έως 640 px στο κέντρο, οδηγίες δεξιά, λήψη κάτω από το viewfinder */
@media (min-width: 1024px) {
  .cam { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 32px; flex: 1; min-height: 0; width: 100%; max-width: var(--content-max-expanded); margin-inline: auto; padding: 0 32px 32px; background: var(--color-camera-bg); }
  .stage { display: flex; flex-direction: column; min-width: 0; }
  .view { padding: 24px 0; gap: 20px; }
  .frame { width: min(640px, 100%, calc(100dvh - var(--header-height) - 340px)); }
  .video { border-radius: 28px; }
  .controls { height: auto; padding: 8px 0 0; background: transparent; }
  .guide { display: flex; flex-direction: column; gap: 16px; align-self: center; background: #000; color: #fff; border-radius: 24px; padding: 24px; }
  .tips { display: flex; flex-direction: column; gap: 12px; font-size: calc(15px * var(--text-scale)); line-height: 1.4; }
  .tips li { display: flex; align-items: center; gap: 12px; }
  .tipico { width: 40px; height: 40px; border-radius: 999px; border: 2px solid #fff; display: inline-flex; align-items: center; justify-content: center; flex: none; }
  .guide__key { color: #b7b1a9; }
  .deniedbody { max-width: 640px; margin-inline: auto; width: 100%; }
}
</style>
