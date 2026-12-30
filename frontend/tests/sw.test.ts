// Service worker: ξεχωριστό cache για food gate και face gate, με έλεγχο περιεχομένου· τίποτα από το /api/.
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { runInNewContext } from 'node:vm'
import { describe, expect, it } from 'vitest'

const SRC = readFileSync(resolve(__dirname, '../src/sw/sw.js'), 'utf-8')
const ORIGIN = 'https://app.test'
const model = new TextEncoder().encode('model')
const SHA = createHash('sha256').update(model).digest('hex')
const ONNX = '/models/food_gate/m.onnx'
const face = new TextEncoder().encode('face')
const FACE_SHA = createHash('sha256').update(face).digest('hex')
const FACE_ONNX = '/models/face_gate/f.onnx'
const META = '/models/food_gate/food_gate_metadata.json'
const WASM = '/assets/ort-wasm-simd-threaded-abc.wasm'
const GAME = ['/assets/BattleView-a1.js', '/assets/foods-b2.webp', '/assets/DoorView-c3.css']
type Stores = Map<string, Map<string, Response>>

function worker(version: string, sha: string, stores: Stores, reply: (path: string) => Response, ort = '1.0.0', faceSha = FACE_SHA, game = GAME.join(',')) {
  const handlers: Record<string, (e: unknown) => void> = {}
  const url = (r: Request | string) => new URL(typeof r === 'string' ? r : r.url, ORIGIN).pathname
  const open = async (name: string) => {
    if (!stores.has(name)) stores.set(name, new Map())
    const store = stores.get(name)!
    return {
      addAll: async (paths: string[]) => { for (const p of paths) store.set(p, new Response(`shell:${p}`)) },
      put: async (r: Request, res: Response) => { store.set(url(r), res) },
      match: async (r: Request | string) => store.get(url(r))?.clone(),
    }
  }
  const caches = {
    open,
    keys: async () => [...stores.keys()],
    delete: async (k: string) => stores.delete(k),
    match: async (r: Request | string) => [...stores.values()].map((s) => s.get(url(r))).find(Boolean)?.clone(),
  }
  let fetched = 0
  runInNewContext(SRC.replaceAll('__SW_VERSION__', version).replaceAll('__FOOD_GATE_SHA256__', sha)
    .replaceAll('__FACE_GATE_SHA256__', faceSha).replaceAll('__ORT_VERSION__', ort).replaceAll('__GAME_ASSETS__', game), {
    self: { addEventListener: (n: string, h: (e: unknown) => void) => { handlers[n] = h }, location: { origin: ORIGIN },
      skipWaiting: async () => undefined, clients: { claim: async () => undefined } },
    caches, crypto, URL, Request, Response, Uint8Array, Array, fetch: async (r: Request | string) => { fetched++; return reply(url(r)) },
  })
  const fire = async (name: string, extra = {}) => {
    const waits: Promise<unknown>[] = []
    let response: Promise<Response> | undefined
    handlers[name]({ waitUntil: (p: Promise<unknown>) => waits.push(p), respondWith: (p: Promise<Response>) => { response = p }, ...extra })
    const res = await response
    await Promise.all(waits)
    return res
  }
  const navigate = (path: string) => fire('fetch', { request: { url: ORIGIN + path, method: 'GET', mode: 'navigate' } })
  return { install: () => fire('install'), activate: () => fire('activate'), navigate, fire,
    get: (path: string) => fire('fetch', { request: new Request(ORIGIN + path) }), fetched: () => fetched }
}
const res = (body: BodyInit, type: string) => () => new Response(body, { headers: { 'content-type': type } })
const gateCache = `pyramid-food-gate-${SHA}-face${FACE_SHA}-ort1.0.0`

describe('service worker', () => {
  it('precache: το app shell (/app, /index.html), όχι η σελίδα υποδοχής στο /', async () => {
    const stores: Stores = new Map()
    await worker('1', SHA, stores, res('', 'text/plain')).install()
    const shell = [...stores.get('pyramid-shell-1')!.keys()]
    expect(shell).toEqual(expect.arrayContaining(['/app', '/index.html', '/manifest.json']))
    expect(shell).not.toContain('/')
  })

  it('εκτός σύνδεσης η εκκίνηση (/app ή /) ανοίγει την εφαρμογή από το cache', async () => {
    const stores: Stores = new Map()
    const offline = () => { throw new TypeError('Failed to fetch') }
    const w = worker('1', SHA, stores, offline)
    await w.install()
    expect(await (await w.navigate('/app'))!.text()).toBe('shell:/index.html')
    expect(await (await w.navigate('/'))!.text()).toBe('shell:/index.html')
  })

  it('το cache του μοντέλου μένει σε νέα έκδοση και σβήνεται μόνο αν αλλάξει το sha256', async () => {
    const stores: Stores = new Map([['pyramid-shell-1', new Map()], [gateCache, new Map()]])
    await worker('2', SHA, stores, res('', 'text/plain')).activate()
    expect([...stores.keys()]).toEqual([gateCache])
    await worker('3', '', stores, res('', 'text/plain')).activate()               // build χωρίς μοντέλο: δεν το αγγίζει
    expect([...stores.keys()]).toEqual([gateCache])
    await worker('4', 'f'.repeat(64), stores, res('', 'text/plain')).activate()
    expect([...stores.keys()]).toEqual([])
  })

  it('νέα έκδοση του ort, ίδιο .onnx: οι παλιές caches με το πρόθεμα σβήνονται, το wasm κατεβαίνει ξανά', async () => {
    const stores: Stores = new Map([[`pyramid-food-gate-${SHA}`, new Map()]])
    await worker('1', SHA, stores, res('παλιό', 'application/wasm')).get(WASM)
    expect([...stores.keys()]).toEqual([`pyramid-food-gate-${SHA}`, gateCache])
    const v2 = worker('2', SHA, stores, res('νέο', 'application/wasm'), '2.0.0')
    await v2.activate()
    expect([...stores.keys()]).toEqual([])
    expect(await (await v2.get(WASM))!.text()).toBe('νέο')
    expect([v2.fetched(), [...stores.keys()]]).toEqual([1, [`pyramid-food-gate-${SHA}-face${FACE_SHA}-ort2.0.0`]])
  })

  it('σωστό .onnx και wasm: μόνιμο cache, χωρίς νέα λήψη μετά από ενημέρωση', async () => {
    const stores: Stores = new Map()
    const v1 = worker('1', SHA, stores, res(model, 'application/octet-stream'))
    const first = await v1.get(ONNX)
    expect(new Uint8Array(await first!.arrayBuffer())).toEqual(model)
    await worker('1', SHA, stores, res('w', 'application/wasm')).get(WASM)
    expect([...stores.get(gateCache)!.keys()]).toEqual([ONNX, WASM])
    const v2 = worker('2', SHA, stores, res('άλλο', 'text/plain'))
    await v2.activate()
    expect(new Uint8Array(await (await v2.get(ONNX))!.arrayBuffer())).toEqual(model)
    await v2.get(WASM)
    expect(v2.fetched()).toBe(0)
  })

  it('face gate: σωστό .onnx στο ίδιο μόνιμο cache· νέο sha256 του face gate σβήνει το cache', async () => {
    const stores: Stores = new Map()
    await worker('1', SHA, stores, res(face, 'application/octet-stream')).get(FACE_ONNX)
    expect([...stores.get(gateCache)!.keys()]).toEqual([FACE_ONNX])
    await worker('2', SHA, stores, res('', 'text/plain'), '1.0.0', 'e'.repeat(64)).activate()
    expect([...stores.keys()]).toEqual([])
  })

  it.each([
    ['λάθος .onnx του face gate', FACE_ONNX, 'χαλασμένο', 'FACE'],
    ['.onnx του food gate στη θέση του face gate', FACE_ONNX, 'model', 'FACE'],
    ['build χωρίς μοντέλο προσώπου', FACE_ONNX, 'face', ''],
  ])('%s: δεν αποθηκεύεται', async (_, path, body, faceSha) => {
    const stores: Stores = new Map()
    await worker('1', SHA, stores, res(body, 'application/octet-stream'), '1.0.0', faceSha === 'FACE' ? FACE_SHA : faceSha).get(path)
    expect([...stores.values()].every((s) => s.size === 0)).toBe(true)
  })

  it.each([
    ['λάθος .onnx', ONNX, 'χαλασμένο', 'application/octet-stream'],
    ['index.html αντί για .onnx', ONNX, '<html>', 'text/html'],
    ['index.html αντί για wasm', WASM, '<html>', 'text/html'],
    ['index.html αντί για metadata', META, '<html>', 'text/html'],
  ])('%s: δεν αποθηκεύεται', async (_, path, body, type) => {
    const stores: Stores = new Map()
    await worker('1', SHA, stores, res(body, type)).get(path)
    expect([...stores.values()].every((s) => s.size === 0)).toBe(true)
  })

  it('το metadata μπαίνει μόνο στο SHELL, άρα ανανεώνεται σε κάθε έκδοση', async () => {
    const stores: Stores = new Map()
    await worker('1', SHA, stores, res('{}', 'application/json')).get(META)
    expect([...stores.keys()]).toEqual(['pyramid-shell-1'])
    const v2 = worker('2', SHA, stores, res('{}', 'application/json'))
    await v2.activate()
    await v2.get(META)
    expect(v2.fetched()).toBe(1)
  })

  describe('Fridge Fight εκτός σύνδεσης', () => {
    const asset = (path: string) => new Response(path, { headers: { 'content-type': 'image/webp' } })
    const visit = (w: ReturnType<typeof worker>) => w.fire('message', { data: { type: 'precache-game' } })
    const cached = (stores: Stores, name: string) => GAME.filter((p) => stores.get(name)?.has(p))

    it('η εγκατάσταση δεν κατεβάζει το παιχνίδι· η πρώτη επίσκεψη στο /cards ναι, μία φορά', async () => {
      const stores: Stores = new Map()
      const w = worker('1', SHA, stores, asset)
      await w.install()
      expect([cached(stores, 'pyramid-shell-1'), w.fetched()]).toEqual([[], 0])
      await visit(w)
      expect(cached(stores, 'pyramid-shell-1')).toEqual(GAME)
      await visit(w)
      expect(w.fetched()).toBe(GAME.length)
    })
    it('νέα έκδοση: όποιος έχει παίξει ξαναπαίρνει το παιχνίδι, τα ίδια αρχεία χωρίς νέα λήψη', async () => {
      const stores: Stores = new Map()
      await visit(worker('1', SHA, stores, asset))
      const next = [GAME[0].replace('a1', 'z9'), GAME[1], GAME[2]]
      const v2 = worker('2', SHA, stores, asset, '1.0.0', FACE_SHA, next.join(','))
      await v2.install()
      await v2.activate()
      expect([...stores.keys()]).toEqual(['pyramid-shell-2'])
      expect(next.every((p) => stores.get('pyramid-shell-2')!.has(p))).toBe(true)
      expect(v2.fetched()).toBe(1)
    })
    it('index.html στη θέση αρχείου, ή χωρίς δίκτυο: δεν αποθηκεύεται, τα υπόλοιπα μπαίνουν', async () => {
      const stores: Stores = new Map()
      await visit(worker('1', SHA, stores, (p) => {
        if (p === GAME[0]) return new Response('<html>', { headers: { 'content-type': 'text/html' } })
        if (p === GAME[1]) throw new TypeError('Failed to fetch')
        return asset(p)
      }))
      expect(cached(stores, 'pyramid-shell-1')).toEqual([GAME[2]])
    })
    it('άλλο μήνυμα δεν κάνει τίποτα· ούτε το index.html αποθηκεύεται ως /assets/', async () => {
      const stores: Stores = new Map()
      const w = worker('1', SHA, stores, () => new Response('<html>', { headers: { 'content-type': 'text/html' } }))
      await w.fire('message', { data: { type: 'x' } })
      expect(w.fetched()).toBe(0)
      await w.get('/assets/old-chunk.js')
      expect([...stores.values()].every((s) => s.size === 0)).toBe(true)
    })
  })

  it('το /api/ δεν περνά ποτέ από το service worker', async () => {
    const stores: Stores = new Map()
    const w = worker('1', SHA, stores, res('{}', 'application/json'))
    expect(await w.get('/api/v1/me')).toBeUndefined()
    expect([w.fetched(), stores.size]).toEqual([0, 0])
  })

  it('κονσόλα: /api/v1/admin/* και /api/v1/auth/staff/* ποτέ στο cache (ούτε GET ούτε POST)· η σελίδα /admin δεν αποθηκεύεται', async () => {
    const stores: Stores = new Map()
    const w = worker('1', SHA, stores, res('[]', 'application/json'))
    for (const path of ['/api/v1/admin/alerts', '/api/v1/admin/alerts/a-1', '/api/v1/admin/system-status', '/api/v1/admin/me',
      '/api/v1/admin/withdrawals', '/api/v1/auth/staff/totp']) {
      expect(await w.get(path)).toBeUndefined()                       // δίκτυο απευθείας, χωρίς respondWith
    }
    const post = await w.fire('fetch', { request: new Request(ORIGIN + '/api/v1/auth/staff/totp', { method: 'POST', body: '{}' }) })
    expect(post).toBeUndefined()
    expect([w.fetched(), stores.size]).toEqual([0, 0])
    await w.navigate('/admin/alerts')                                // πλοήγηση: δίκτυο, τίποτα στο cache
    expect([...stores.values()].every((s) => s.size === 0)).toBe(true)
  })
})
