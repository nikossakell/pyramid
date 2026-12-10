// api/client.ts: Bearer, 401 → M09, 403 study_ended / not_yet_available, 429 Retry-After, λήξη χρόνου και offline →
// status 0, σώμα JSON ή raw image/jpeg.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installBrowser } from './helpers/browser'
import { ApiError, OFFLINE, installApiHandlers, request } from '@/api/client'

const h = { token: vi.fn(), onUnauthorized: vi.fn(), onStudyEnded: vi.fn(), onNotYetAvailable: vi.fn() }
let fetchMock: ReturnType<typeof vi.fn>

function reply(status: number, body: unknown = null, headers: Record<string, string> = {}): void {
  fetchMock.mockResolvedValue(new Response(body === null ? null : JSON.stringify(body), { status, headers }))
}
async function fail(p: Promise<unknown>): Promise<ApiError> {
  try { await p } catch (e) { return e as ApiError }
  throw new Error('δεν απέτυχε')
}
const sent = () => fetchMock.mock.calls[0] as [string, RequestInit & { headers: Record<string, string> }]

describe('api client', () => {
  beforeEach(() => {
    installBrowser()
    fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    for (const f of Object.values(h)) f.mockReset()
    h.token.mockReturnValue('jwt-1')
    installApiHandlers(h)
  })
  afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

  it('Bearer από το auth store, /api/v1, χωρίς cookies· auth:false χωρίς header', async () => {
    reply(200, { ok: true })
    expect(await request('/me')).toEqual({ ok: true })
    const [url, init] = sent()
    expect(url).toBe('http://localhost/api/v1/me')
    expect(init.headers.Authorization).toBe('Bearer jwt-1')
    expect(init.credentials).toBe('omit')
    fetchMock.mockClear(); reply(200, {})
    await request('/auth/login', { method: 'POST', json: {}, auth: false })
    expect(sent()[1].headers.Authorization).toBeUndefined()
  })

  it('JSON σώμα ή raw image/jpeg', async () => {
    reply(200, {})
    await request('/meals/text', { method: 'POST', json: { text: 'φακές' } })
    expect(sent()[1].headers['Content-Type']).toBe('application/json')
    expect(sent()[1].body).toBe('{"text":"φακές"}')
    fetchMock.mockClear(); reply(200, {})
    const blob = new Blob([new Uint8Array([0xff, 0xd8])], { type: 'image/jpeg' })
    await request('/meals/photo', { method: 'POST', blob })
    expect(sent()[1].headers['Content-Type']).toBe('image/jpeg')
    expect(sent()[1].body).toBe(blob)
  })

  it('401 με token → onUnauthorized (M09)· 401 χωρίς token όχι', async () => {
    reply(401, { detail: 'invalid_token' })
    expect((await fail(request('/me'))).status).toBe(401)
    expect(h.onUnauthorized).toHaveBeenCalledTimes(1)
    h.token.mockReturnValue(null); reply(401, { detail: 'invalid_credentials' })
    await fail(request('/auth/login', { method: 'POST', json: {}, auth: false }))
    expect(h.onUnauthorized).toHaveBeenCalledTimes(1)
  })

  it('403 study_ended → onStudyEnded, σε οποιοδήποτε αίτημα', async () => {
    reply(403, { study_ended: true })
    const e = await fail(request('/meals'))
    expect(e.detail).toBe('study_ended')
    expect(h.onStudyEnded).toHaveBeenCalledTimes(1)
    expect(h.onNotYetAvailable).not.toHaveBeenCalled()
  })

  it('403 not_yet_available → onNotYetAvailable', async () => {
    reply(403, { detail: 'not_yet_available' })
    expect((await fail(request('/me'))).detail).toBe('not_yet_available')
    expect(h.onNotYetAvailable).toHaveBeenCalledTimes(1)
  })

  it('429 → retryAfter από το Retry-After', async () => {
    reply(429, { detail: 'too_many_attempts' }, { 'Retry-After': '120' })
    const e = await fail(request('/auth/login', { method: 'POST', json: {}, auth: false }))
    expect([e.status, e.retryAfter]).toEqual([429, 120])
  })

  it('λήξη χρόνου → status 0 aborted· χωρίς δίκτυο → status 0 offline', async () => {
    vi.useFakeTimers()
    fetchMock.mockImplementation((_u: string, init: RequestInit) => new Promise((_r, rej) => {
      init.signal?.addEventListener('abort', () => rej(new DOMException('aborted', 'AbortError')))
    }))
    const p = fail(request('/meals/text', { method: 'POST', json: {}, timeoutMs: 1000 }))
    await vi.advanceTimersByTimeAsync(1001)
    const e = await p
    expect([e.status, e.detail]).toEqual([OFFLINE, 'aborted'])
    vi.useRealTimers()
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
    const off = await fail(request('/me'))
    expect([off.status, off.detail]).toEqual([OFFLINE, 'offline'])
  })

  it('204 → undefined', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))
    expect(await request('/meals/x', { method: 'DELETE' })).toBeUndefined()
  })
})
