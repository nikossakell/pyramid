/**
 * Ένα κείμενο ανά λόγο μη διαθεσιμότητας (503), κοινό για όλες τις οθόνες. Ο client (api/client.ts) έχει ήδη
 * κανονικοποιήσει το σώμα σε ApiError.detail (ServiceDetail). Ουδέτερα κείμενα, χωρίς τεχνικούς όρους· στο lib/copy.ts.
 */
import { ApiError, type ServiceDetail } from '@/api/client'
import { ASK_BUSY_COPY, FOODS_UNAVAILABLE_COPY, PHOTO_BUSY_COPY, PHOTO_UNAVAILABLE_COPY, SERVICE_UNAVAILABLE_COPY } from './copy'

const MESSAGES: Record<ServiceDetail, string> = {
  photo_unavailable: PHOTO_UNAVAILABLE_COPY,
  photo_busy: PHOTO_BUSY_COPY,
  foods_unavailable: FOODS_UNAVAILABLE_COPY,
  ask_busy: ASK_BUSY_COPY,
  service_unavailable: SERVICE_UNAVAILABLE_COPY,
}

/** Κείμενο για detail 503. `fallback` αντικαθιστά το γενικό service_unavailable (π.χ. «Ο βοηθός δεν είναι διαθέσιμος»). */
export function serviceMessage(detail: string, fallback?: string): string {
  if (detail === 'service_unavailable' && fallback) return fallback
  return MESSAGES[detail as ServiceDetail] ?? fallback ?? SERVICE_UNAVAILABLE_COPY
}

/** Το σφάλμα είναι 503 (υπηρεσία μη διαθέσιμη, όχι λάθος του παιδιού ούτε offline). */
export const isServiceUnavailable = (e: unknown): e is ApiError => e instanceof ApiError && e.status === 503
