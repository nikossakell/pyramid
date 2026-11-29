// Food gate του browser: προεπεξεργασία, fail-closed, κατώφλι, και golden (πραγματικό μοντέλο, canvas του Skia).
// Golden: skip ΜΟΝΟ αν λείπει ο φάκελος των εικόνων. Αν λείπει το μοντέλο, το test ΑΠΟΤΥΓΧΑΝΕΙ. Η ανοχή δεν αλλάζει.
import { existsSync, readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'
import { createHash } from 'node:crypto'
import { createCanvas, loadImage } from '@napi-rs/canvas'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { preprocess, type Preprocess } from '@/ml/foodGate'

const ROOT = resolve(__dirname, '../..')
const MODEL_DIR = join(ROOT, 'models/food_gate_browser')
const GOLDEN = join(homedir(), 'datasets/food_gate_golden')
const TOLERANCE = 0.02
const P: Preprocess = { resize_shorter_side: 256, center_crop: 224, mean: [0.5, 0.25, 0], std: [0.5, 0.25, 1] }
const asDom = <T>(x: unknown): T => x as T
const newCanvas = () => asDom<HTMLCanvasElement>(createCanvas(1, 1))

const pin = vi.hoisted(() => ({ value: '' }))
vi.mock('@/ml/foodGatePin', () => ({ get FOOD_GATE_METADATA_SHA256() { return pin.value } }))

const run = vi.fn()
const create = vi.fn(async () => ({ run }))
const ortEnv = vi.hoisted(() => ({ wasm: {} as { wasmBinary?: ArrayBuffer } }))
vi.mock('onnxruntime-web/wasm', () => ({
  env: ortEnv, InferenceSession: { create }, Tensor: class { constructor(public type: string, public data: Float32Array, public dims: number[]) {} },
}))
vi.mock('onnxruntime-web/ort-wasm-simd-threaded.wasm?url', () => ({ default: '/assets/ort.wasm' }))

describe('preprocess', () => {
  it('κόβει το κεντρικό τετράγωνο και γράφει NCHW RGB κανονικοποιημένο', () => {
    const src = createCanvas(800, 600)
    const ctx = src.getContext('2d')
    ctx.fillStyle = 'rgb(0,0,255)'                                    // περιθώριο: δεν πρέπει να φτάσει στο μοντέλο
    ctx.fillRect(0, 0, 800, 600)
    const side = (600 * 224) / 256
    ctx.fillStyle = 'rgb(255,51,0)'
    ctx.fillRect((800 - side) / 2 - 4, (600 - side) / 2 - 4, side + 8, side + 8)
    const t = preprocess(asDom<CanvasImageSource>(src), 800, 600, P, newCanvas())
    const n = 224 * 224
    expect(t).toHaveLength(3 * n)
    for (const i of [0, 223, n >> 1, n - 1]) {
      expect(t[i]).toBeCloseTo(1, 5)                                  // R: (1 - 0.5) / 0.5
      expect(t[n + i]).toBeCloseTo((0.2 - 0.25) / 0.25, 5)            // G
      expect(t[2 * n + i]).toBeCloseTo(0, 5)                          // B
    }
  })
})

describe('φόρτωση και απόφαση', () => {
  const model = new TextEncoder().encode('model')
  const sha = createHash('sha256').update(model).digest('hex')
  let fetchMock: ReturnType<typeof vi.fn>

  function metadata(sha256: string, threshold = 0.25): string {
    return JSON.stringify({ food_index: 0, browser: { file: 'm.onnx', sha256, threshold, preprocess: P } })
  }
  function serve(sha256: string): void {
    const meta = metadata(sha256)
    pin.value = createHash('sha256').update(meta).digest('hex')
    fetchMock = vi.fn(async (url: string) => new Response(url.endsWith('.json') ? meta : model))
    vi.stubGlobal('fetch', fetchMock)
  }
  const square = () => asDom<HTMLCanvasElement>(createCanvas(448, 448))

  beforeEach(() => {
    vi.resetModules()
    create.mockClear()
    run.mockReset()
    vi.stubGlobal('createImageBitmap', () => undefined)
    vi.stubGlobal('document', { createElement: newCanvas })
    serve(sha)
  })
  afterEach(() => vi.unstubAllGlobals())

  it('φορτώνει μία φορά, μόνο από το /models/food_gate/', async () => {
    const gate = await import('@/ml/foodGate')
    await Promise.all([gate.loadFoodGate(), gate.loadFoodGate()])
    expect(gate.gateStatus.value).toBe('ready')
    expect(create).toHaveBeenCalledTimes(1)
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual(
      ['/models/food_gate/food_gate_metadata.json', '/models/food_gate/m.onnx', '/assets/ort.wasm'])
    expect(ortEnv.wasm.wasmBinary?.byteLength).toBe(model.byteLength)      // το ort δεν κατεβάζει τίποτα μόνο του
  })

  it('λάθος sha256: δεν δημιουργείται session, κατάσταση failed για όλη τη συνεδρία, χωρίς νέα λήψη', async () => {
    serve('0'.repeat(64))
    const gate = await import('@/ml/foodGate')
    await expect(gate.loadFoodGate()).rejects.toThrow()
    expect(gate.gateStatus.value).toBe('failed')
    expect(create).not.toHaveBeenCalled()
    serve(sha)
    await expect(gate.loadFoodGate()).rejects.toThrow()
    expect(gate.gateStatus.value).toBe('failed')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  const broken: [string, (url: string) => boolean, () => Promise<Response>][] = [
    ['offline στο metadata', (u) => u.endsWith('.json'), async () => { throw new TypeError('Failed to fetch') }],
    ['HTTP 503 στο μοντέλο', (u) => u.endsWith('.onnx'), async () => new Response('', { status: 503 })],
    ['διακοπή στη μέση του wasm', (u) => u.endsWith('.wasm'), async () => new Response(new ReadableStream({ start: (c) => c.error(new Error('cut')) }))],
  ]
  it.each(broken)('προσωρινή αποτυχία (%s): retry, και το επόμενο πάτημα πετυχαίνει', async (_, matches, reply) => {
    const gate = await import('@/ml/foodGate')
    const ok = fetchMock
    vi.stubGlobal('fetch', (url: string, init?: RequestInit) => (matches(url) ? reply() : ok(url, init)))
    await expect(gate.loadFoodGate()).rejects.toThrow()
    expect(gate.gateStatus.value).toBe('retry')
    expect(create).not.toHaveBeenCalled()
    vi.stubGlobal('fetch', ok)
    await gate.loadFoodGate()
    expect(gate.gateStatus.value).toBe('ready')
  })

  it('timeout λήψης: retry', async () => {
    const gate = await import('@/ml/foodGate')
    vi.useFakeTimers()
    try {
      vi.stubGlobal('fetch', (_: string, init: RequestInit) => new Promise((_ok, reject) => {
        init.signal!.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
      }))
      const result = expect(gate.loadFoodGate()).rejects.toThrow()
      await vi.advanceTimersByTimeAsync(gate.DOWNLOAD_TIMEOUT_MS)
      await result
      expect(gate.gateStatus.value).toBe('retry')
    } finally {
      vi.useRealTimers()
    }
  })

  it('αποτυχία δημιουργίας session: failed, χωρίς νέα προσπάθεια', async () => {
    create.mockRejectedValueOnce(new Error('session'))
    const gate = await import('@/ml/foodGate')
    await expect(gate.loadFoodGate()).rejects.toThrow()
    expect(gate.gateStatus.value).toBe('failed')
    const calls = fetchMock.mock.calls.length
    await expect(gate.loadFoodGate()).rejects.toThrow()
    expect([fetchMock.mock.calls.length, create.mock.calls.length]).toEqual([calls, 1])
  })

  it('αλλαγή ΜΟΝΟ του κατωφλίου στο metadata: failed, το μοντέλο δεν κατεβαίνει', async () => {
    const changed = vi.fn(async (_url: string) => new Response(metadata(sha, 0.01)))
    vi.stubGlobal('fetch', changed)
    const gate = await import('@/ml/foodGate')
    await expect(gate.loadFoodGate()).rejects.toThrow('metadata_sha256')
    expect(gate.gateStatus.value).toBe('failed')
    expect(changed).toHaveBeenCalledTimes(1)
    expect(create).not.toHaveBeenCalled()
  })

  it('το pin του κώδικα είναι το sha256 του αντιγράφου στο git', async () => {
    const real = await vi.importActual<typeof import('@/ml/foodGatePin')>('@/ml/foodGatePin')
    const copy = readFileSync(join(ROOT, 'docs/results/food_gate_v2/food_gate_metadata.json'))
    expect(real.FOOD_GATE_METADATA_SHA256).toBe(createHash('sha256').update(copy).digest('hex'))
  })

  it('browser χωρίς createImageBitmap: failed', async () => {
    vi.stubGlobal('createImageBitmap', undefined)
    const gate = await import('@/ml/foodGate')
    await expect(gate.loadFoodGate()).rejects.toThrow()
    expect(gate.gateStatus.value).toBe('failed')
  })

  it.each([[0.25, true], [0.2499, false], [0.9, true], [0, false]])('P(food) = %f → %s (το ίσο με το κατώφλι δεν απορρίπτεται)', async (p, expected) => {
    run.mockResolvedValue({ probs: { data: [p, 1 - p] } })
    const gate = await import('@/ml/foodGate')
    expect(await gate.mayBeFood(square())).toBe(expected)
  })

  it.each([NaN, -1, 2])('μη έγκυρο σκορ %f: σφάλμα και failed, ποτέ αποδοχή', async (p) => {
    run.mockResolvedValue({ probs: { data: [p, 0] } })
    const gate = await import('@/ml/foodGate')
    await expect(gate.mayBeFood(square())).rejects.toThrow()
    expect(gate.gateStatus.value).toBe('failed')
    await expect(gate.loadFoodGate()).rejects.toThrow()               // μένει failed, δεν ξαναφορτώνει
    expect(create).toHaveBeenCalledTimes(1)
  })

  it('δεν γράφει τίποτα στην κονσόλα και μηδενίζει την είσοδο', async () => {
    const spies = (['log', 'info', 'warn', 'error', 'debug'] as const).map((m) => vi.spyOn(console, m))
    let input: Float32Array | undefined
    run.mockImplementation(async (feeds: { input: { data: Float32Array } }) => {
      input = feeds.input.data
      expect(input.some((v) => v !== 0)).toBe(true)
      return { probs: { data: [0.1, 0.9] } }
    })
    const gate = await import('@/ml/foodGate')
    expect(await gate.mayBeFood(square())).toBe(false)
    expect(input!.every((v) => v === 0)).toBe(true)
    for (const s of spies) { expect(s).not.toHaveBeenCalled(); s.mockRestore() }
  })
})

describe.skipIf(!existsSync(GOLDEN))(`golden (${GOLDEN})`, () => {
  it(`|Δs_mob| < ${TOLERANCE} στις αρχικές εικόνες`, async () => {
    const ort = await vi.importActual<typeof import('onnxruntime-web')>('onnxruntime-web/wasm')
    const meta = JSON.parse(readFileSync(join(MODEL_DIR, 'food_gate_metadata.json'), 'utf-8'))
    const { file, sha256, threshold, preprocess: p } = meta.browser
    const bytes = readFileSync(join(MODEL_DIR, file))
    expect(createHash('sha256').update(bytes).digest('hex')).toBe(sha256)
    ort.env.wasm.numThreads = 1
    ort.env.wasm.wasmBinary = readFileSync(join(ROOT, 'frontend/node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm'))   // όπως στο foodGate.ts
    const session = await ort.InferenceSession.create(new Uint8Array(bytes), { executionProviders: ['wasm'] })
    const score = async (src: unknown, w: number, h: number): Promise<number> => {
      const input = preprocess(asDom<CanvasImageSource>(src), w, h, p, newCanvas())
      const { probs } = await session.run({ input: new ort.Tensor('float32', input, [1, 3, p.center_crop, p.center_crop]) })
      return Number(probs.data[meta.food_index])
    }
    const expected: { file: string; s_mob: number }[] = JSON.parse(readFileSync(join(GOLDEN, 'expected.json'), 'utf-8'))
    expect(expected.length).toBeGreaterThan(0)
    const rows = []
    for (const e of expected) {
      const img = await loadImage(readFileSync(join(GOLDEN, e.file)))
      // Σε canvas πρώτα: το @napi-rs/canvas αγνοεί το imageSmoothingQuality όταν η πηγή του drawImage είναι Image.
      const full = createCanvas(img.width, img.height)
      full.getContext('2d').drawImage(img, 0, 0)
      const got = await score(full, img.width, img.height)
      // Όπως στην εφαρμογή (imagePrep.captureSquare): το τετράγωνο που στέλνεται. Μόνο αναφορά, χωρίς κριτήριο.
      const side = Math.min(img.width, img.height), out = Math.min(448, side)
      const sq = createCanvas(out, out)
      const sqCtx = sq.getContext('2d')
      sqCtx.imageSmoothingQuality = 'high'
      sqCtx.drawImage(full, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, out, out)
      const app = await score(sq, out, out)
      rows.push({ file: e.file, expected: e.s_mob, got, delta: Math.abs(got - e.s_mob), flip: (got < threshold) !== (e.s_mob < threshold),
        app, app_flip: (app < threshold) !== (e.s_mob < threshold) })
    }
    console.table(rows)
    console.log(`flips: original ${rows.filter((r) => r.flip).length}, app square ${rows.filter((r) => r.app_flip).length} / ${rows.length}`)
    expect(rows.filter((r) => !(r.delta < TOLERANCE))).toEqual([])
  }, 60_000)
})
