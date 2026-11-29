/**
 * Food gate #1 στον browser (MobileNetV3-Small, onnxruntime-web / wasm). Μόνο ΑΠΟΡΡΙΠΤΕΙ: την αποδοχή τη δίνει ο server.
 * Κατώφλι, προεπεξεργασία και sha256 διαβάζονται από το food_gate_metadata.json, ποτέ από τον κώδικα. Όλα από τον δικό
 * μας server (και το wasm)· καμία κλήση σε CDN. Fail-closed: αν δεν φορτώσει, διαφέρει το sha256 ή σκάσει, η
 * «Φωτογραφία» δεν είναι διαθέσιμη (R6). Κανένα σκορ σε UI, κονσόλα, localStorage ή IndexedDB.
 */
import { ref } from 'vue'
import { FOOD_GATE_METADATA_SHA256 } from './foodGatePin'

const BASE = '/models/food_gate/'

export type Preprocess = { resize_shorter_side: number; center_crop: number; mean: number[]; std: number[] }
type Metadata = { food_index: number; browser: { file: string; sha256: string; threshold: number; preprocess: Preprocess } }
type Gate = { threshold: number; preprocess: Preprocess; run: (input: Float32Array) => Promise<number> }
/** retry: σφάλμα δικτύου, το επόμενο πάτημα «Φωτογραφία» ξαναδοκιμάζει. failed: σφάλμα ακεραιότητας ή εκτέλεσης, μένει
 *  μέχρι να ξαναφορτωθεί η εφαρμογή (μόνο στη μνήμη, κανένα storage). Και στα δύο η φωτογραφία δεν είναι διαθέσιμη. */
export type GateStatus = 'idle' | 'loading' | 'ready' | 'retry' | 'failed'

export const DOWNLOAD_TIMEOUT_MS = 120_000                    // ΠΡΟΣΧΕΔΙΟ (R7): ανά αρχείο (το wasm είναι ~15 MB)

class NetworkError extends Error {}

export const gateStatus = ref<GateStatus>('idle')
let pending: Promise<Gate> | null = null

/** Κεντρικό τετράγωνο πλευράς min(w,h)·center_crop/resize_shorter_side → canvas center_crop² → NCHW float32. */
export function preprocess(source: CanvasImageSource, width: number, height: number, p: Preprocess, canvas: HTMLCanvasElement): Float32Array {
  const size = p.center_crop
  const side = (Math.min(width, height) * size) / p.resize_shorter_side
  canvas.width = size
  canvas.height = size
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) throw new Error('canvas')
  ctx.imageSmoothingEnabled = true
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(source, (width - side) / 2, (height - side) / 2, side, side, 0, 0, size, size)
  const rgba = ctx.getImageData(0, 0, size, size).data
  const n = size * size
  const out = new Float32Array(3 * n)
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++) out[c * n + i] = (rgba[i * 4 + c] / 255 - p.mean[c]) / p.std[c]
  }
  rgba.fill(0)
  return out
}

async function sha256(data: ArrayBuffer): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', data))   // μόνο σε HTTPS / localhost, όπως η κάμερα
  return Array.from(digest, (b) => b.toString(16).padStart(2, '0')).join('')
}

/** Ολόκληρο το αρχείο. Offline, HTTP σφάλμα, διακοπή ή timeout → NetworkError. */
async function download(url: string, cache: RequestCache = 'default'): Promise<ArrayBuffer> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), DOWNLOAD_TIMEOUT_MS)
  try {
    const res = await fetch(url, { signal: controller.signal, cache })
    if (!res.ok) throw new Error('http')
    return await res.arrayBuffer()
  } catch {
    throw new NetworkError('network')
  } finally {
    clearTimeout(timer)
  }
}

async function load(): Promise<Gate> {
  if (typeof createImageBitmap !== 'function') throw new Error('unsupported')
  // no-cache: επανέλεγχος με τον server, ώστε παλιό αντίγραφο στο HTTP cache να μη διαφέρει από το pin μετά από ενημέρωση
  const raw = await download(`${BASE}food_gate_metadata.json`, 'no-cache')
  if ((await sha256(raw)) !== FOOD_GATE_METADATA_SHA256) throw new Error('metadata_sha256')    // τα ίδια bytes διαβάζονται
  const { food_index, browser }: Metadata = JSON.parse(new TextDecoder().decode(raw))
  if (!/^[\w.-]+\.onnx$/.test(browser.file) || !(browser.threshold > 0 && browser.threshold < 1)) throw new Error('metadata')
  const model = await download(BASE + browser.file)
  if ((await sha256(model)) !== browser.sha256) throw new Error('sha256')

  const [ort, { default: wasm }] = await Promise.all([
    import('onnxruntime-web/wasm'),
    import('onnxruntime-web/ort-wasm-simd-threaded.wasm?url'),
  ]).catch(() => { throw new NetworkError('import') })
  // Το wasm το κατεβάζουμε εμείς: αν το κατέβαζε το ort και κοβόταν το δίκτυο, το ort δεν θα ξαναδοκίμαζε στην ίδια σελίδα.
  ort.env.wasm.wasmBinary = await download(wasm)
  ort.env.wasm.numThreads = 1                                // χωρίς SharedArrayBuffer (δεν χρειάζονται headers COOP/COEP)
  const session = await ort.InferenceSession.create(new Uint8Array(model), { executionProviders: ['wasm'] })
  const size = browser.preprocess.center_crop
  return {
    threshold: browser.threshold,
    preprocess: browser.preprocess,
    run: async (input) => {
      const { probs } = await session.run({ input: new ort.Tensor('float32', input, [1, 3, size, size]) })
      return Number(probs.data[food_index])                  // το softmax είναι ήδη μέσα στο μοντέλο
    },
  }
}

/** Φόρτωση μία φορά, όταν πατηθεί «Φωτογραφία». Μετά από retry ξαναδοκιμάζει, μετά από failed όχι. */
export function loadFoodGate(): Promise<Gate> {
  if (gateStatus.value === 'failed') return Promise.reject(new Error('failed'))
  if (!pending) {
    gateStatus.value = 'loading'
    pending = load().then(
      (gate) => { gateStatus.value = 'ready'; return gate },
      (e) => { fail(e); throw e },
    )
  }
  return pending
}

function fail(e: unknown): void {
  pending = null
  gateStatus.value = e instanceof NetworkError ? 'retry' : 'failed'
}

/** false: η εικόνα ΔΕΝ στέλνεται. Σφάλμα: η φωτογραφία γίνεται μη διαθέσιμη και σηκώνεται exception. */
export async function mayBeFood(square: HTMLCanvasElement): Promise<boolean> {
  const canvas = document.createElement('canvas')
  let input: Float32Array | null = null
  try {
    const gate = await loadFoodGate()
    input = preprocess(square, square.width, square.height, gate.preprocess, canvas)
    const p = await gate.run(input)
    if (!(p >= 0 && p <= 1 + 1e-6)) throw new Error('score')      // και NaN
    return !(p < gate.threshold)
  } catch (e) {
    fail(e)
    throw e
  } finally {
    input?.fill(0)
    canvas.width = 0
    canvas.height = 0
  }
}
