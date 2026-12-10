// 503 (item 2): ο client δίνει ΕΝΑ detail ανά λόγο και το lib/serviceMessages.ts ένα ουδέτερο κείμενο ανά detail.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { installBrowser } from './helpers/browser'
import { ApiError, request } from '@/api/client'
import { isServiceUnavailable, serviceMessage } from '@/lib/serviceMessages'
import {
  ASK_BUSY_COPY, ASK_UNAVAILABLE_COPY, FOODS_UNAVAILABLE_COPY, PHOTO_BUSY_COPY, PHOTO_UNAVAILABLE_COPY, SERVICE_UNAVAILABLE_COPY,
} from '@/lib/copy'

function reply503(body: unknown): void {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body === null ? '' : JSON.stringify(body), { status: 503 })))
}
async function detailFor(body: unknown): Promise<string> {
  try { await request('/x'); return 'no error' } catch (e) { return (e as ApiError).detail }
}

describe('503 στον client', () => {
  afterEach(() => vi.unstubAllGlobals())

  it.each([
    [{ photo_unavailable: true }, 'photo_unavailable'],
    [{ photo_busy: true }, 'photo_busy'],
    [{ foods_unavailable: true }, 'foods_unavailable'],
    [{ ask_busy: true }, 'ask_busy'],
    [{ ask_unavailable: true }, 'service_unavailable'],
    [{ detail: 'something_else' }, 'service_unavailable'],
    [null, 'service_unavailable'],
  ])('%j → %s', async (body, want) => {
    installBrowser()
    reply503(body)
    expect(await detailFor(body)).toBe(want)
  })
})

describe('κείμενο ανά detail', () => {
  it.each([
    ['photo_unavailable', PHOTO_UNAVAILABLE_COPY],
    ['photo_busy', PHOTO_BUSY_COPY],
    ['foods_unavailable', FOODS_UNAVAILABLE_COPY],
    ['ask_busy', ASK_BUSY_COPY],
    ['service_unavailable', SERVICE_UNAVAILABLE_COPY],
    ['unknown', SERVICE_UNAVAILABLE_COPY],
  ])('%s', (detail, text) => {
    expect(serviceMessage(detail)).toBe(text)
  })

  it('το foods_unavailable έχει το εγκεκριμένο κείμενο της καταγραφής', () => {
    expect(FOODS_UNAVAILABLE_COPY).toBe('Η καταγραφή δεν είναι διαθέσιμη αυτή τη στιγμή. Δοκίμασε ξανά σε λίγο.')
  })

  it('fallback μόνο για το γενικό service_unavailable (Βοηθός)', () => {
    expect(serviceMessage('service_unavailable', ASK_UNAVAILABLE_COPY)).toBe(ASK_UNAVAILABLE_COPY)
    expect(serviceMessage('ask_busy', ASK_UNAVAILABLE_COPY)).toBe(ASK_BUSY_COPY)
  })

  it('isServiceUnavailable μόνο για 503', () => {
    expect(isServiceUnavailable(new ApiError(503, 'photo_busy'))).toBe(true)
    expect(isServiceUnavailable(new ApiError(0, 'offline'))).toBe(false)
    expect(isServiceUnavailable(new Error('x'))).toBe(false)
  })
})
