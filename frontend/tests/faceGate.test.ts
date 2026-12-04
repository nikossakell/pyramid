// Face gate του browser: κοινή πηγή παραμέτρων με τον server, δύο κλίμακες, φόρτωση μετά το food gate, fail-closed,
// κατώφλι, μηδενισμός. Golden (πραγματικό μοντέλο, canvas του Skia) στο tests/yunet.test.ts.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { createCanvas } from '@napi-rs/canvas'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

const ROOT = resolve(__dirname, '../..')
const PARAMS = JSON.parse(readFileSync(join(ROOT, 'backend/ai_pipeline/vision/face_gate_params.json'), 'utf-8'))
const asDom = <T>(x: unknown): T => x as T

const food = vi.hoisted(() => ({ status: { value: 'idle' }, load: async (): Promise<unknown> => undefined }))
vi.mock('@/ml/foodGate', () => ({
  DOWNLOAD_TIMEOUT_MS: 120_000,
  get gateStatus() { return food.status },
  loadFoodGate: () => food.load(),
}))
const run = vi.fn()
const create = vi.fn(async () => ({ run }))
vi.mock('onnxruntime-web/wasm', () => ({
  InferenceSession: { create }, Tensor: class { constructor(public type: string, public data: Float32Array, public dims: number[]) {} },
}))

/** Έξοδοι YuNet για την είσοδο [1,3,H,W] με ένα prior score = sqrt(s·s) στο stride 32 (όπως tests/api/photos.py). */
function outputs(dims: number[], s: number): Record<string, { data: Float32Array }> {
  const [, , h, w] = dims
  const out: Record<string, { data: Float32Array }> = {}
  for (const st of [8, 16, 32]) {
    const n = (w / st) * (h / st)
    out[`cls_${st}`] = { data: new Float32Array(n) }
    out[`obj_${st}`] = { data: new Float32Array(n) }
    out[`bbox_${st}`] = { data: new Float32Array(4 * n) }
  }
  out.cls_32.data[0] = s
  out.obj_32.data[0] = s
  return out
}
const model = new TextEncoder().encode('yunet')

describe('κοινή πηγή με τον server', () => {
  it('κατώφλι, δεύτερη κλίμακα, αρχείο και sha256 από το face_gate_params.json', async () => {
    const g = await import('@/ml/faceGate')
    expect([g.FACE_THRESHOLD, g.SMALL_SIDE, g.FACE_MODEL_SHA256, g.FACE_MODEL_URL]).toEqual(
      [PARAMS.threshold, PARAMS.small_side, PARAMS.sha256, `/models/face_gate/${PARAMS.model_file}`])
    expect(g.FACE_THRESHOLD).toBe(0.75)                                  // Απόφαση 19
  })

  it.each([[70.5, 70], [71.5, 72], [71.43, 71], [2.5, 2], [3.5, 4], [160, 160]])('roundHalfEven(%f) = %i, όπως η Python', async (x, y) => {
    const { roundHalfEven } = await import('@/ml/faceGate')
    expect(roundHalfEven(x)).toBe(y)
  })
})

describe('δύο κλίμακες', () => {
  it.each([
    [448, 448, [[448, 448], [160, 160]]],
    [448, 200, [[448, 200], [160, 71]]],
    [161, 100, [[161, 100], [160, 99]]],
    [160, 160, [[160, 160]]],
    [64, 64, [[64, 64]]],
  ])('%i×%i → %j (ποτέ μεγέθυνση)', async (w, h, sizes) => {
    const { scales } = await import('@/ml/faceGate')
    const got = scales(asDom<HTMLCanvasElement>(createCanvas(w, h)))
    expect(got.map((s) => [s.width, s.height])).toEqual(sizes)
    for (const s of got) expect(s.data).toHaveLength(s.width * s.height * 4)
  })
})

describe('φόρτωση, απόφαση, fail-closed', () => {
  let fetchMock: ReturnType<typeof vi.fn>
  const square = () => asDom<HTMLCanvasElement>(createCanvas(448, 448))

  function serve(bytes: Uint8Array): void {
    fetchMock = vi.fn(async () => new Response(bytes))
    vi.stubGlobal('fetch', fetchMock)
  }

  beforeEach(() => {
    vi.resetModules()
    create.mockClear()
    run.mockReset()
    food.status = ref('ready')
    food.load = async () => undefined
    serve(model)
  })
  afterEach(() => vi.unstubAllGlobals())

  it('φορτώνει μία φορά, ΜΕΤΑ το food gate, μόνο το /models/face_gate/<αρχείο>', async () => {
    const order: string[] = []
    food.load = async () => { order.push('food') }
    const g = await import('@/ml/faceGate')
    vi.spyOn(globalThis.crypto.subtle, 'digest').mockImplementation(async () => {
      order.push('face_sha')
      return Uint8Array.from(Buffer.from(PARAMS.sha256, 'hex')).buffer
    })
    await Promise.all([g.loadFaceGate(), g.loadFaceGate()])
    expect(g.faceStatus.value).toBe('ready')
    expect(order).toEqual(['food', 'face_sha'])
    expect(create).toHaveBeenCalledTimes(1)
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([`/models/face_gate/${PARAMS.model_file}`])
    vi.restoreAllMocks()
  })

  it('λάθος sha256: δεν δημιουργείται session, failed για όλη τη συνεδρία, χωρίς νέα λήψη', async () => {
    const g = await import('@/ml/faceGate')
    expect(createHash('sha256').update(model).digest('hex')).not.toBe(PARAMS.sha256)
    await expect(g.loadFaceGate()).rejects.toThrow('sha256')
    expect([g.faceStatus.value, create.mock.calls.length]).toEqual(['failed', 0])
    await expect(g.loadFaceGate()).rejects.toThrow()
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('offline: retry, και το επόμενο πάτημα ξαναδοκιμάζει', async () => {
    vi.stubGlobal('fetch', async () => { throw new TypeError('Failed to fetch') })
    const g = await import('@/ml/faceGate')
    await expect(g.loadFaceGate()).rejects.toThrow()
    expect(g.faceStatus.value).toBe('retry')
    serve(model)
    await expect(g.loadFaceGate()).rejects.toThrow('sha256')               // ξαναδοκίμασε (και βρήκε λάθος αρχείο)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it.each([['retry', 'retry'], ['failed', 'failed']])('food gate %s → face gate %s, χωρίς λήψη μοντέλου', async (foodState, faceState) => {
    food.load = async () => { food.status.value = foodState; throw new Error('food') }
    const g = await import('@/ml/faceGate')
    await expect(g.loadFaceGate()).rejects.toThrow()
    expect(g.faceStatus.value).toBe(faceState)
    expect(fetchMock).not.toHaveBeenCalled()
  })

  async function ready() {
    const g = await import('@/ml/faceGate')
    vi.spyOn(globalThis.crypto.subtle, 'digest').mockResolvedValue(Uint8Array.from(Buffer.from(PARAMS.sha256, 'hex')).buffer)
    await g.loadFaceGate()
    return g
  }
  afterEach(() => vi.restoreAllMocks())

  it.each([[0.75, true], [0.7499, false], [0.9, true], [0, false]])('face_max = %f → πρόσωπο %s (το ίσο με το κατώφλι είναι πρόσωπο)', async (s, expected) => {
    run.mockImplementation(async (feeds: { input: { dims: number[] } }) => outputs(feeds.input.dims, s))
    const g = await ready()
    expect(await g.hasFace(square())).toBe(expected)
  })

  it('μέγιστο των δύο κλιμάκων: πρόσωπο μόνο στο 160', async () => {
    const shapes: number[][] = []
    run.mockImplementation(async (feeds: { input: { dims: number[] } }) => {
      shapes.push(feeds.input.dims)
      return outputs(feeds.input.dims, feeds.input.dims[3] === 160 ? 0.8 : 0.3)
    })
    const g = await ready()
    expect(await g.hasFace(square())).toBe(true)
    expect(shapes).toEqual([[1, 3, 448, 448], [1, 3, 160, 160]])
  })

  it.each([NaN, Infinity])('μη πεπερασμένη έξοδος (%f): σφάλμα και failed, ποτέ «χωρίς πρόσωπο»', async (s) => {
    run.mockImplementation(async (feeds: { input: { dims: number[] } }) => outputs(feeds.input.dims, s))
    const g = await ready()
    await expect(g.hasFace(square())).rejects.toThrow()
    expect(g.faceStatus.value).toBe('failed')
    await expect(g.loadFaceGate()).rejects.toThrow()
    expect(create).toHaveBeenCalledTimes(1)
  })

  it('μηδενίζει εισόδους και canvas, τίποτα στην κονσόλα', async () => {
    const spies = (['log', 'info', 'warn', 'error', 'debug'] as const).map((m) => vi.spyOn(console, m))
    const inputs: Float32Array[] = []
    run.mockImplementation(async (feeds: { input: { data: Float32Array; dims: number[] } }) => {
      inputs.push(feeds.input.data)
      return outputs(feeds.input.dims, 0.1)
    })
    const src = createCanvas(448, 448)
    const ctx = src.getContext('2d')
    ctx.fillStyle = 'rgb(200,100,50)'
    ctx.fillRect(0, 0, 448, 448)
    const g = await ready()
    expect(await g.hasFace(asDom<HTMLCanvasElement>(src))).toBe(false)
    expect(inputs).toHaveLength(2)
    for (const x of inputs) expect(x.every((v) => v === 0)).toBe(true)
    for (const s of spies) expect(s).not.toHaveBeenCalled()
  })
})

describe('pillowBilinear = Pillow Image.resize(BILINEAR)', () => {
  const CASES = JSON.parse(readFileSync(join(ROOT, 'backend/tests/fixtures/pillow_bilinear_cases.json'), 'utf-8')).cases as
    { name: string; size: [number, number]; out: [number, number]; sha256_rgb_out: string; rgb_out?: number[] }[]
  it.each(CASES.map((c) => [c.name, c] as const))('%s: ίδια pixels με το Pillow', async (_, c) => {
    const { pillowBilinear } = await import('@/ml/faceGate')
    const [w, h] = c.size
    const rgba = new Uint8ClampedArray(w * h * 4)
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      for (let ch = 0; ch < 3; ch++) rgba[(y * w + x) * 4 + ch] = (x * 37 + y * 91 + ch * 53 + ((x * y) % 17)) % 256
      rgba[(y * w + x) * 4 + 3] = 255
    }
    const out = pillowBilinear(rgba, w, h, c.out[0], c.out[1])
    const rgb = Uint8Array.from(out.filter((_v, i) => i % 4 !== 3))
    if (c.rgb_out) expect(Array.from(rgb)).toEqual(c.rgb_out)
    expect(createHash('sha256').update(rgb).digest('hex')).toBe(c.sha256_rgb_out)
  })
})
