/**
 * Είσοδος και αποκωδικοποίηση του YuNet (face gate). Καθαρές συναρτήσεις, χωρίς onnxruntime.
 * Προδιαγραφή: docs/face_gate_decode.md (ίδια με το backend/ai_pipeline/vision/yunet.py· κοινά tests στο
 * backend/tests/fixtures/yunet_decode_cases.json). Τα σημεία προσώπου (kps_*) δεν διαβάζονται. Κάθε ασυνέπεια στις
 * εξόδους πετά Error (fail-closed), ποτέ «καμία ανίχνευση». Αριθμητική float32 με Math.fround, όπως το OpenCV.
 */

export const STRIDES = [8, 16, 32] as const
export const DIVISOR = 32                             // συμπλήρωση όπως το OpenCV (padWithDivisor)
export const MAX_SIDE = 640                           // όριο λογικής εισόδου (όχι κατώφλι)· η εφαρμογή στέλνει ≤ 448
export const INPUT_NAME = 'input'
export const OUTPUT_NAMES = ['cls', 'obj', 'bbox'].flatMap((k) => STRIDES.map((s) => `${k}_${s}`))
export const NMS_THRESHOLD = 0.3                      // προεπιλογή του cv2.FaceDetectorYN.create
export const TOP_K = 5000                             // προεπιλογή του cv2.FaceDetectorYN.create

/** Κουτί στο σύστημα της εισόδου (padW×padH) και score. Μένει στη μνήμη· ποτέ σε UI, κονσόλα ή storage. */
export type Face = { x: number; y: number; w: number; h: number; score: number }
export type Outputs = Record<string, ArrayLike<number>>
export type DecodeOptions = { padW: number; padH: number; nmsThreshold?: number; topK?: number }
export type ModelInput = { data: Float32Array; padW: number; padH: number }

const f = Math.fround

/** Επόμενο πολλαπλάσιο του 32 (OpenCV: ((n - 1) / 32 + 1) * 32). */
export const padSize = (n: number): number => (Math.floor((n - 1) / DIVISOR) + 1) * DIVISOR

/** RGBA (π.χ. getImageData) width×height, 1…maxSide → [1, 3, padH, padW] float32 BGR 0…255, μηδενικά δεξιά/κάτω. */
export function makeInput(rgba: ArrayLike<number>, width: number, height: number, maxSide = MAX_SIDE): ModelInput {
  if (!(Number.isInteger(width) && Number.isInteger(height) && width > 0 && height > 0 && width <= maxSide && height <= maxSide)) {
    throw new Error('yunet_input_size')
  }
  if (rgba.length !== width * height * 4) throw new Error('yunet_input_format')
  const padW = padSize(width)
  const padH = padSize(height)
  const plane = padW * padH
  const out = new Float32Array(3 * plane)
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = (y * width + x) * 4
      const o = y * padW + x
      out[o] = rgba[i + 2]
      out[plane + o] = rgba[i + 1]
      out[2 * plane + o] = rgba[i]
    }
  }
  return { data: out, padW, padH }
}

type Stride = { s: number; cols: number; score: Float32Array; bbox: ArrayLike<number> }

function perStride(outputs: Outputs, padW: number, padH: number): Stride[] {
  if (!(Number.isInteger(padW) && Number.isInteger(padH) && padW > 0 && padH > 0 && padW % DIVISOR === 0 && padH % DIVISOR === 0)) {
    throw new Error('yunet_pad_size')
  }
  return STRIDES.map((s) => {
    const cols = padW / s
    const n = cols * (padH / s)
    const cls = outputs[`cls_${s}`]
    const obj = outputs[`obj_${s}`]
    const bbox = outputs[`bbox_${s}`]
    if (!cls || !obj || !bbox) throw new Error('yunet_output_missing')
    if (cls.length !== n || obj.length !== n || bbox.length !== 4 * n) throw new Error('yunet_output_shape')
    const score = new Float32Array(n)
    for (let i = 0; i < n; i++) {
      const c = f(cls[i])
      const o = f(obj[i])
      if (!Number.isFinite(c) || !Number.isFinite(o)) throw new Error('yunet_output_not_finite')
      score[i] = f(Math.sqrt(f(Math.min(Math.max(c, 0), 1) * Math.min(Math.max(o, 0), 1))))
    }
    for (let i = 0; i < 4 * n; i++) if (!Number.isFinite(f(bbox[i]))) throw new Error('yunet_output_not_finite')
    return { s, cols, score, bbox }
  })
}

/** Μέγιστο score σε όλα τα priors (spec §6). */
export function maxScore(outputs: Outputs, padW: number, padH: number): number {
  let best = 0
  for (const { score } of perStride(outputs, padW, padH)) for (const v of score) if (v > best) best = v
  return best
}

/** Αποκωδικοποίηση και NMS όπως το cv2.FaceDetectorYN (spec §3–§5). Φθίνον score. */
export function decode(outputs: Outputs, scoreThreshold: number, opts: DecodeOptions): Face[] {
  const { padW, padH, nmsThreshold = NMS_THRESHOLD, topK = TOP_K } = opts
  const thr = f(scoreThreshold)
  const faces: Face[] = []
  for (const { s, cols, score, bbox } of perStride(outputs, padW, padH)) {
    for (let idx = 0; idx < score.length; idx++) {
      if (score[idx] < thr) continue
      const r = Math.floor(idx / cols)
      const c = idx % cols
      const w = f(f(Math.exp(f(bbox[idx * 4 + 2]))) * s)
      const h = f(f(Math.exp(f(bbox[idx * 4 + 3]))) * s)
      if (!Number.isFinite(w) || !Number.isFinite(h)) throw new Error('yunet_box_not_finite')
      const x = f(f(f(c + f(bbox[idx * 4])) * s) - f(w / 2))
      const y = f(f(f(r + f(bbox[idx * 4 + 1])) * s) - f(h / 2))
      faces.push({ x, y, w, h, score: score[idx] })
    }
  }
  return nms(faces, thr, f(nmsThreshold), topK)
}

type Rect = [number, number, number, number]

function overlap(a: Rect, b: Rect): number {
  const areaA = a[2] * a[3]
  const areaB = b[2] * b[3]
  if (areaA + areaB <= 0) return 1
  const x1 = Math.max(a[0], b[0])
  const y1 = Math.max(a[1], b[1])
  const x2 = Math.min(a[0] + a[2], b[0] + b[2])
  const y2 = Math.min(a[1] + a[3], b[1] + b[3])
  const inter = x2 > x1 && y2 > y1 ? (x2 - x1) * (y2 - y1) : 0
  return f(1 - f(1 - inter / (areaA + areaB - inter)))
}

function nms(faces: Face[], thr: number, nmsThr: number, topK: number): Face[] {
  if (faces.length <= 1) return faces
  const rects = faces.map((b): Rect => [Math.trunc(b.x), Math.trunc(b.y), Math.trunc(b.w), Math.trunc(b.h)])
  let order = faces.map((_, i) => i).filter((i) => faces[i].score > thr)
  order.sort((i, j) => faces[j].score - faces[i].score)          // σταθερή ταξινόμηση (ES2019)
  if (topK > 0) order = order.slice(0, topK)
  const kept: number[] = []
  for (const i of order) if (kept.every((k) => overlap(rects[i], rects[k]) <= nmsThr)) kept.push(i)
  return kept.map((i) => faces[i])
}
