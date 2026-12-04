// Third-party code notice: the functions coeffs(), clip8() and pillowBilinear() below are a TypeScript port of the
// bilinear resampling in Pillow 13.0.0, file src/libImaging/Resample.c (precompute_coeffs, normalize_coeffs_8bpc,
// ImagingResampleHorizontal/Vertical_8bpc, ImagingResampleInner). That code is distributed under the MIT-CMU License:
//   Copyright © 1997-2011 by Secret Labs AB
//   Copyright © 1995-2011 by Fredrik Lundh and contributors
//   Copyright © 2010 by Jeffrey 'Alex' Clark and contributors
// Full licence text: ./LICENSE-Pillow.txt (copied verbatim from the installed pillow-13.0.0.dist-info/licenses/LICENSE,
// lines 1-30). The rest of this file is PYRAMID code (MIT, see /LICENSE).
/**
 * Face gate στον browser (YuNet 2026may, onnxruntime-web / wasm), ΠΡΙΝ το food gate, στο ΙΔΙΟ παγωμένο τετράγωνο.
 * Πρόσωπο → η εικόνα ΔΕΝ στέλνεται και δεν μετρά στις αναστολές (ο server δεν μαθαίνει τίποτα).
 * Μοντέλο, sha256, κατώφλι και δεύτερη κλίμακα: ΜΙΑ πηγή με τον server, το
 * backend/ai_pipeline/vision/face_gate_params.json (μπαίνει στο bundle στο build· όχι αντιγραμμένοι αριθμοί).
 * Δύο κλίμακες και αποκωδικοποίηση όπως ο server (face_gate.scales, yunet.ts = yunet.py). Η σμίκρυνση της δεύτερης
 * κλίμακας είναι μεταφορά του Pillow BILINEAR (pillowBilinear), ΟΧΙ canvas: ίδια pixels με τον server. Fail-closed όπως το food
 * gate (Απόφαση 14 του 2026-11-28): retry σε σφάλμα δικτύου, failed σε κάθε άλλο· και στα δύο η φωτογραφία δεν είναι
 * διαθέσιμη. Το wasm το φορτώνει το food gate (foodGate.ts): το face gate φορτώνει ΜΕΤΑ από αυτό. Κανένα σκορ σε UI,
 * κονσόλα, localStorage ή IndexedDB· καμία συντεταγμένη πουθενά.
 */
import { ref } from 'vue'
import params from '../../../backend/ai_pipeline/vision/face_gate_params.json'
import { DOWNLOAD_TIMEOUT_MS, gateStatus, loadFoodGate, type GateStatus } from './foodGate'
import { INPUT_NAME, OUTPUT_NAMES, makeInput, maxScore, type ModelInput, type Outputs } from './yunet'

export const FACE_MODEL_URL = `/models/face_gate/${params.model_file}`
export const FACE_MODEL_SHA256: string = params.sha256
export const FACE_THRESHOLD: number = params.threshold       // ΠΡΟΣΧΕΔΙΟ (R7), Αποφάσεις 17-19
export const SMALL_SIDE: number = params.small_side           // ΠΡΟΣΧΕΔΙΟ (R7), Απόφαση 10

export type Scale = { data: Uint8ClampedArray; width: number; height: number }
export type RunFn = (input: ModelInput) => Promise<Outputs>

class NetworkError extends Error {}

export const faceStatus = ref<GateStatus>('idle')
let pending: Promise<RunFn> | null = null

/** round() της Python (μισό προς το άρτιο): ίδιες διαστάσεις δεύτερης κλίμακας με τον server. */
export function roundHalfEven(x: number): number {
  const r = Math.round(x)
  return Math.abs(x % 1) === 0.5 && r % 2 !== 0 ? r - 1 : r
}

const PRECISION_BITS = 22                                   // Pillow: 32 - 8 - 2

/** Συντελεστές ενός άξονα, όπως το precompute_coeffs + normalize_coeffs_8bpc του Pillow (BILINEAR, support 1). */
function coeffs(inSize: number, outSize: number): { bounds: Int32Array; kk: Int32Array; ksize: number } {
  const scale = inSize / outSize
  const filterscale = Math.max(1, scale)
  const support = filterscale                               // BILINEAR.support = 1.0
  const ksize = Math.ceil(support) * 2 + 1
  const bounds = new Int32Array(outSize * 2)
  const kk = new Int32Array(outSize * ksize)
  const k = new Float64Array(ksize)
  for (let xx = 0; xx < outSize; xx++) {
    const center = (xx + 0.5) * scale
    const xmin = Math.max(0, Math.trunc(center - support + 0.5))
    const xmax = Math.min(inSize, Math.trunc(center + support + 0.5)) - xmin
    let ww = 0
    k.fill(0)
    for (let x = 0; x < xmax; x++) {
      const t = Math.abs((x + xmin - center + 0.5) / filterscale)
      k[x] = t < 1 ? 1 - t : 0
      ww += k[x]
    }
    for (let x = 0; x < ksize; x++) {
      const v = ww !== 0 && x < xmax ? k[x] / ww : 0
      kk[xx * ksize + x] = v < 0 ? Math.trunc(-0.5 + v * (1 << PRECISION_BITS)) : Math.trunc(0.5 + v * (1 << PRECISION_BITS))
    }
    bounds[xx * 2] = xmin
    bounds[xx * 2 + 1] = xmax
  }
  return { bounds, kk, ksize }
}

const clip8 = (ss: number): number => { const v = ss >> PRECISION_BITS; return v < 0 ? 0 : v > 255 ? 255 : v }

/** Image.resize((outW, outH), Image.BILINEAR) του Pillow για RGB, ίδια pixels (fixed point 22 bit, σειρά περασμάτων
 *  όπως το ImagingResampleInner). Είσοδος/έξοδος RGBA· το alpha της εξόδου είναι 255. */
export function pillowBilinear(rgba: ArrayLike<number>, w: number, h: number, outW: number, outH: number): Uint8ClampedArray {
  const horizontalFirst = !((h - outH) > 0 && (h - outH) > (w - outW) * 2)
  const pass = (src: ArrayLike<number>, sw: number, sh: number, horizontal: boolean): Uint8ClampedArray => {
    const dw = horizontal ? outW : sw
    const dh = horizontal ? sh : outH
    const { bounds, kk, ksize } = coeffs(horizontal ? sw : sh, horizontal ? outW : outH)
    const dst = new Uint8ClampedArray(dw * dh * 4)
    for (let y = 0; y < dh; y++) {
      for (let x = 0; x < dw; x++) {
        const o = horizontal ? x : y
        const min = bounds[o * 2]
        const n = bounds[o * 2 + 1]
        for (let c = 0; c < 3; c++) {
          let ss = 1 << (PRECISION_BITS - 1)
          for (let i = 0; i < n; i++) {
            const idx = horizontal ? (y * sw + min + i) * 4 + c : ((min + i) * sw + x) * 4 + c
            ss += src[idx] * kk[o * ksize + i]
          }
          dst[(y * dw + x) * 4 + c] = clip8(ss)
        }
        dst[(y * dw + x) * 4 + 3] = 255
      }
    }
    return dst
  }
  const needH = outW !== w
  const needV = outH !== h
  let img: ArrayLike<number> = rgba
  let [cw, ch] = [w, h]
  const order: boolean[] = horizontalFirst ? [true, false] : [false, true]
  for (const horizontal of order) {
    if (horizontal ? !needH : !needV) continue
    const next = pass(img, cw, ch, horizontal)
    if (img !== rgba) (img as Uint8ClampedArray).fill(0)
    img = next
    if (horizontal) cw = outW
    else ch = outH
  }
  return img === rgba ? Uint8ClampedArray.from(rgba) : (img as Uint8ClampedArray)
}

/** Οι δύο κλίμακες όπως το face_gate.scales() του server, ως RGBA: το τετράγωνο όπως είναι, και (μόνο αν είναι
 *  μεγαλύτερο) σμίκρυνση Pillow BILINEAR ώστε η μεγαλύτερη πλευρά να είναι SMALL_SIDE. Ποτέ μεγέθυνση. */
export function scales(square: HTMLCanvasElement): Scale[] {
  const { width, height } = square
  const src = square.getContext('2d', { willReadFrequently: true })
  if (!src || !width || !height) throw new Error('canvas')
  const out: Scale[] = [{ data: src.getImageData(0, 0, width, height).data, width, height }]
  const longest = Math.max(width, height)
  if (longest > SMALL_SIDE) {
    const w2 = Math.max(1, roundHalfEven((width * SMALL_SIDE) / longest))
    const h2 = Math.max(1, roundHalfEven((height * SMALL_SIDE) / longest))
    out.push({ data: pillowBilinear(out[0].data, width, height, w2, h2), width: w2, height: h2 })
  }
  return out
}

/** Μέγιστο score προσώπου στις δύο κλίμακες (όπως το YuNetFaceGate.score). Μηδενίζει ό,τι διάβασε από την εικόνα. */
export async function faceMax(square: HTMLCanvasElement, run: RunFn): Promise<number> {
  const buffers: { fill: (v: number) => unknown }[] = []
  try {
    let best = 0
    for (const s of scales(square)) {
      buffers.push(s.data)
      const input = makeInput(s.data, s.width, s.height)
      buffers.push(input.data)
      best = Math.max(best, maxScore(await run(input), input.padW, input.padH))
    }
    if (!(best >= 0 && best <= 1)) throw new Error('score')     // και NaN
    return best
  } finally {
    for (const b of buffers) b.fill(0)
  }
}

async function sha256(data: ArrayBuffer): Promise<string> {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', data))
  return Array.from(digest, (b) => b.toString(16).padStart(2, '0')).join('')
}

/** Ολόκληρο το αρχείο. Offline, HTTP σφάλμα, διακοπή ή timeout → NetworkError (όπως το foodGate.ts). */
async function download(url: string): Promise<ArrayBuffer> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), DOWNLOAD_TIMEOUT_MS)
  try {
    const res = await fetch(url, { signal: controller.signal })
    if (!res.ok) throw new Error('http')
    return await res.arrayBuffer()
  } catch {
    throw new NetworkError('network')
  } finally {
    clearTimeout(timer)
  }
}

async function load(): Promise<RunFn> {
  try {
    await loadFoodGate()                                   // ort + wasm (μία φορά, από το food gate)
  } catch {
    throw gateStatus.value === 'retry' ? new NetworkError('food_gate') : new Error('food_gate')
  }
  if (!/^[\w.-]+\.onnx$/.test(params.model_file) || !/^[0-9a-f]{64}$/.test(FACE_MODEL_SHA256)
      || !(FACE_THRESHOLD > 0 && FACE_THRESHOLD <= 1) || !(Number.isInteger(SMALL_SIDE) && SMALL_SIDE > 0)) {
    throw new Error('params')
  }
  const model = await download(FACE_MODEL_URL)
  if ((await sha256(model)) !== FACE_MODEL_SHA256) throw new Error('sha256')
  const ort = await import('onnxruntime-web/wasm').catch(() => { throw new NetworkError('import') })
  const session = await ort.InferenceSession.create(new Uint8Array(model), { executionProviders: ['wasm'] })
  return async ({ data, padW, padH }) => {
    const result = await session.run({ [INPUT_NAME]: new ort.Tensor('float32', data, [1, 3, padH, padW]) }, [...OUTPUT_NAMES])
    return Object.fromEntries(OUTPUT_NAMES.map((n) => [n, result[n].data as Float32Array]))
  }
}

/** Φόρτωση μία φορά, μετά το food gate. Μετά από retry ξαναδοκιμάζει, μετά από failed όχι. */
export function loadFaceGate(): Promise<RunFn> {
  if (faceStatus.value === 'failed') return Promise.reject(new Error('failed'))
  if (!pending) {
    faceStatus.value = 'loading'
    pending = load().then(
      (run) => { faceStatus.value = 'ready'; return run },
      (e) => { fail(e); throw e },
    )
  }
  return pending
}

function fail(e: unknown): void {
  pending = null
  faceStatus.value = e instanceof NetworkError ? 'retry' : 'failed'
}

/** true: πρόσωπο, η εικόνα ΔΕΝ στέλνεται. Σφάλμα: η φωτογραφία γίνεται μη διαθέσιμη και σηκώνεται exception. */
export async function hasFace(square: HTMLCanvasElement): Promise<boolean> {
  try {
    const run = await loadFaceGate()
    return (await faceMax(square, run)) >= FACE_THRESHOLD     // ίσο με το κατώφλι = πρόσωπο, όπως ο server
  } catch (e) {
    fail(e)
    throw e
  }
}
