// Αποκωδικοποίηση YuNet (src/ml/yunet.ts) με συνθετικούς τανυστές γνωστής απάντησης.
// Ίδιες περιπτώσεις με το backend/tests/unit/test_yunet.py (backend/tests/fixtures/yunet_decode_cases.json).
import { existsSync, readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { OUTPUT_NAMES, STRIDES, TOP_K, decode, makeInput, maxScore, type Outputs } from '@/ml/yunet'

type Hit = { s: number; r: number; c: number; cls: number; obj: number; bbox: number[] }
type Box = { x: number; y: number; w: number; h: number; score: number }
type Case = { name: string; pad: [number, number]; score_threshold: number; top_k?: number; hits: Hit[]; expected: Box[]; max_score: number }
type ErrCase = { name: string; drop?: string; truncate?: string; set?: [string, number, number | string]; pad?: [number, number]; fns: string[] }
type InputCase = { name: string; max_side?: number; rgb?: number[][][]; rgb_fill?: [number, number, number[]]
  expected_shape?: number[]; expected_nonzero?: number[][] }

const ROOT = resolve(__dirname, '../..')
const CASES = JSON.parse(readFileSync(join(ROOT, 'backend/tests/fixtures/yunet_decode_cases.json'), 'utf-8'))
const TOL: number = CASES.tolerance
const DECODE: Case[] = CASES.decode
const BASE = DECODE.find((c) => c.name === CASES.errors.base)!

const padOf = (c: { pad: [number, number] }): [number, number] => c.pad

function tensors(c: Case): Record<string, Float32Array> {
  const [padW, padH] = padOf(c)
  const out: Record<string, Float32Array> = {}
  for (const s of STRIDES) {
    const n = (padW / s) * (padH / s)
    out[`cls_${s}`] = new Float32Array(n)
    out[`obj_${s}`] = new Float32Array(n)
    out[`bbox_${s}`] = new Float32Array(4 * n)
  }
  for (const h of c.hits) {
    const idx = h.r * (padW / h.s) + h.c
    out[`cls_${h.s}`][idx] = h.cls
    out[`obj_${h.s}`][idx] = h.obj
    out[`bbox_${h.s}`].set(h.bbox, idx * 4)
  }
  return out
}

const runDecode = (c: Case, outputs: Outputs, pad = padOf(c)) =>
  decode(outputs, c.score_threshold, { padW: pad[0], padH: pad[1], topK: c.top_k ?? TOP_K })

/** RGB γραμμές (ή γέμισμα) → RGBA (alpha 255), όπως το getImageData. */
function rgba(c: InputCase): { data: Uint8ClampedArray; width: number; height: number } {
  const rgb = c.rgb ?? Array.from({ length: c.rgb_fill![1] }, () => Array.from({ length: c.rgb_fill![0] }, () => c.rgb_fill![2]))
  const height = rgb.length
  const width = rgb[0].length
  const data = new Uint8ClampedArray(width * height * 4)
  rgb.flat().forEach((p, i) => data.set([...p, 255], i * 4))
  return { data, width, height }
}

describe('decode: γνωστές απαντήσεις', () => {
  it.each(DECODE.map((c) => [c.name, c] as const))('%s', (_, c) => {
    const got = runDecode(c, tensors(c))
    expect(got).toHaveLength(c.expected.length)
    got.forEach((face, i) => {
      for (const k of ['x', 'y', 'w', 'h', 'score'] as const) expect(Math.abs(face[k] - c.expected[i][k])).toBeLessThan(TOL)
    })
    expect(Math.abs(maxScore(tensors(c), ...padOf(c)) - c.max_score)).toBeLessThan(TOL)
  })
})

describe('fail-closed', () => {
  it.each((CASES.errors.cases as ErrCase[]).map((e) => [e.name, e] as const))('%s', (_, e) => {
    const outputs: Record<string, Float32Array> = tensors(BASE)
    if (e.drop) delete outputs[e.drop]
    if (e.truncate) outputs[e.truncate] = outputs[e.truncate].slice(0, -1)
    if (e.set) outputs[e.set[0]][e.set[1]] = Number(e.set[2] === 'nan' ? NaN : e.set[2] === 'inf' ? Infinity : e.set[2])
    const pad = e.pad ?? padOf(BASE)
    for (const fn of e.fns) {
      expect(() => (fn === 'decode' ? runDecode(BASE, outputs, pad) : maxScore(outputs, ...pad))).toThrow()
    }
  })
})

describe('makeInput', () => {
  it.each((CASES.make_input as InputCase[]).map((c) => [c.name, c] as const))('%s', (_, c) => {
    const { data, width, height } = rgba(c)
    const x = makeInput(data, width, height)
    const [, , padH, padW] = c.expected_shape!
    expect([x.padW, x.padH, x.data.length]).toEqual([padW, padH, 3 * padW * padH])
    const want = new Float32Array(3 * padW * padH)
    if (c.rgb_fill) {
      const [w, h, px] = c.rgb_fill
      for (let ch = 0; ch < 3; ch++) for (let y = 0; y < h; y++) for (let x0 = 0; x0 < w; x0++) want[ch * padW * padH + y * padW + x0] = px[2 - ch]
    }
    for (const [ch, y, x0, v] of c.expected_nonzero ?? []) want[ch * padW * padH + y * padW + x0] = v
    expect(Array.from(x.data)).toEqual(Array.from(want))
  })
  it.each((CASES.make_input_errors as InputCase[]).map((c) => [c.name, c] as const))('%s', (_, c) => {
    const { data, width, height } = rgba(c)
    expect(() => makeInput(data, width, height, c.max_side)).toThrow()
  })
  it('απορρίπτει μήκος που δεν ταιριάζει με width×height×4', () => {
    expect(() => makeInput(new Uint8ClampedArray(12), 2, 2, 4)).toThrow()
  })
})

it('ονόματα εξόδων ίδια με την Python', () => {
  expect(OUTPUT_NAMES).toEqual(['cls_8', 'cls_16', 'cls_32', 'obj_8', 'obj_16', 'obj_32', 'bbox_8', 'bbox_16', 'bbox_32'])
})

// Golden στο onnxruntime-web (wasm): ίδιες ακριβώς είσοδοι με την Python (scripts/make_face_gate_golden.py) και
// σύγκριση με το cv2.FaceDetectorYN. Skip ΜΟΝΟ αν λείπει ο φάκελος· αν λείπει ή διαφέρει το μοντέλο, ΑΠΟΤΥΓΧΑΝΕΙ.
const FACE_GOLDEN = join(homedir(), 'datasets/face_gate_golden')
const FACE_MODEL = join(ROOT, 'models/face_gate/face_detection_yunet_2026may.onnx')
type GoldenItem = { file: string; width: number; height: number; sha256: string; scores: Record<string, number[]> }

describe.skipIf(!existsSync(FACE_GOLDEN))(`golden onnxruntime-web (${FACE_GOLDEN})`, () => {
  it('ίδιος αριθμός ανιχνεύσεων και |Δscore| < 1e-3 με το cv2, καμία ανίχνευση στο 0,7', async () => {
    const ort = await import('onnxruntime-web/wasm')
    const expected = JSON.parse(readFileSync(join(FACE_GOLDEN, 'expected.json'), 'utf-8'))
    const bytes = readFileSync(FACE_MODEL)
    expect(createHash('sha256').update(bytes).digest('hex')).toBe(expected.model_sha256)
    ort.env.wasm.numThreads = 1
    ort.env.wasm.wasmBinary = readFileSync(join(ROOT, 'frontend/node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm'))
    const session = await ort.InferenceSession.create(new Uint8Array(bytes), { executionProviders: ['wasm'] })
    const items: GoldenItem[] = expected.items
    expect(items).toHaveLength(20)
    const problems: unknown[] = []
    const totals: Record<string, number> = {}
    let worst = 0
    for (const item of items) {
      const raw = readFileSync(join(FACE_GOLDEN, item.file))
      expect(createHash('sha256').update(raw).digest('hex')).toBe(item.sha256)
      const rgbaPx = new Uint8ClampedArray(item.width * item.height * 4)
      for (let i = 0; i < item.width * item.height; i++) rgbaPx.set([raw[i * 3], raw[i * 3 + 1], raw[i * 3 + 2], 255], i * 4)
      const { data, padW, padH } = makeInput(rgbaPx, item.width, item.height)
      const result = await session.run({ input: new ort.Tensor('float32', data, [1, 3, padH, padW]) })
      const outputs: Outputs = Object.fromEntries(OUTPUT_NAMES.map((n) => [n, result[n].data as Float32Array]))
      for (const [thr, theirs] of Object.entries(item.scores)) {
        const ours = decode(outputs, Number(thr), { padW, padH })
        totals[thr] = (totals[thr] ?? 0) + ours.length
        if (ours.length !== theirs.length) { problems.push([item.file, thr, 'count', ours.length, theirs.length]); continue }
        ours.forEach((f, i) => {
          const d = Math.abs(f.score - theirs[i])
          worst = Math.max(worst, d)
          if (!(d < 1e-3)) problems.push([item.file, thr, d])
        })
        if (Number(thr) === 0.7 && ours.length) problems.push([item.file, 'face_at_0.7'])
      }
    }
    console.log(`ort-web golden: totals ${JSON.stringify(totals)}, max |Δscore| = ${worst.toExponential(2)}`)
    expect(problems).toEqual([])
  }, 60_000)
})

// Ροή του browser στις golden: τετράγωνο 448 σε canvas (Skia) → faceGate.faceMax (δύο κλίμακες με canvas, ort-web)
// έναντι του face_max του server (Pillow) από το scripts/make_face_gate_golden.py. Η κλίμακα 448 είναι ίδια είσοδος·
// η 160 βγαίνει από το pillowBilinear (μεταφορά του Pillow BILINEAR). Κριτήριο: ίδια απόφαση στο FACE_THRESHOLD και
// |Δface_max| < FACE_MAX_TOL, και το ίδιο όριο χωριστά για την κλίμακα 160 (στις golden το μέγιστο είναι στο 448)·
// στο 160 τα pixels του pillowBilinear πρέπει να είναι ΙΔΙΑ με του Pillow.
const FACE_MAX_TOL = 0.02                                   // ΠΡΟΣΧΕΔΙΟ: ίδιο με το food gate (Απόφαση 17 του 2026-11-28)

describe.skipIf(!existsSync(FACE_GOLDEN))(`golden ροής browser (${FACE_GOLDEN})`, () => {
  it(`ίδια απόφαση με τον server και |Δface_max| < ${FACE_MAX_TOL}`, async () => {
    const ort = await import('onnxruntime-web/wasm')
    const { createCanvas } = await import('@napi-rs/canvas')
    const { FACE_THRESHOLD, faceMax, scales } = await import('@/ml/faceGate')
    const expected = JSON.parse(readFileSync(join(FACE_GOLDEN, 'expected.json'), 'utf-8'))
    expect(expected.threshold).toBe(FACE_THRESHOLD)
    ort.env.wasm.numThreads = 1
    ort.env.wasm.wasmBinary = readFileSync(join(ROOT, 'frontend/node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm'))
    const session = await ort.InferenceSession.create(new Uint8Array(readFileSync(FACE_MODEL)), { executionProviders: ['wasm'] })
    const run = async ({ data, padW, padH }: { data: Float32Array; padW: number; padH: number }) => {
      const r = await session.run({ input: new ort.Tensor('float32', data, [1, 3, padH, padW]) })
      return Object.fromEntries(OUTPUT_NAMES.map((n) => [n, r[n].data as Float32Array]))
    }
    const squares: GoldenItem[] & { face_max: number }[] = expected.items.filter((i: { face_max?: number }) => i.face_max !== undefined)
    expect(squares).toHaveLength(10)
    const rows = []
    for (const item of squares) {
      const raw = readFileSync(join(FACE_GOLDEN, item.file))
      const square = createCanvas(item.width, item.height)
      const ctx = square.getContext('2d')
      const img = ctx.createImageData(item.width, item.height)
      for (let i = 0; i < item.width * item.height; i++) img.data.set([raw[i * 3], raw[i * 3 + 1], raw[i * 3 + 2], 255], i * 4)
      ctx.putImageData(img, 0, 0)
      const got = await faceMax(square as unknown as HTMLCanvasElement, run)
      // Μόνο η κλίμακα 160: pillowBilinear (browser) έναντι Pillow (server): ίδια pixels, άρα ίδιο score.
      const small = scales(square as unknown as HTMLCanvasElement)[1]
      const pyRaw = readFileSync(join(FACE_GOLDEN, item.file.replace(/_\d+x\d+\.rgb$/, `_${small.width}x${small.height}.rgb`)))
      const pyRgba = new Uint8ClampedArray(small.width * small.height * 4)
      for (let i = 0; i < small.width * small.height; i++) pyRgba.set([pyRaw[i * 3], pyRaw[i * 3 + 1], pyRaw[i * 3 + 2], 255], i * 4)
      const max160 = async (rgba: Uint8ClampedArray) => {
        const x = makeInput(rgba, small.width, small.height)
        return maxScore(await run(x), x.padW, x.padH)
      }
      const [b160, s160] = [await max160(small.data), await max160(pyRgba)]
      let diffPx = 0
      for (let i = 0; i < pyRgba.length; i++) if (pyRgba[i] !== small.data[i]) diffPx++
      rows.push({ file: item.file, server: item.face_max, browser: got, delta: Math.abs(got - item.face_max),
        flip: (got >= FACE_THRESHOLD) !== (item.face_max >= FACE_THRESHOLD), server160: s160, browser160: b160,
        delta160: Math.abs(b160 - s160), diffPx })
    }
    console.table(rows)
    console.log(`browser flow: max |Δface_max| = ${Math.max(...rows.map((r) => r.delta)).toExponential(2)}, flips ${rows.filter((r) => r.flip).length}/10, `
      + `scale 160 only: max |Δ| = ${Math.max(...rows.map((r) => r.delta160)).toExponential(2)}`)
    expect(rows.filter((r) => r.flip || !(r.delta < FACE_MAX_TOL) || !(r.delta160 < FACE_MAX_TOL) || r.diffPx)).toEqual([])
  }, 60_000)
})
