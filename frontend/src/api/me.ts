// GET / PATCH /me — μόνο {arm, avatar_id, photo_available, photo_status}.
// POST /me/withdraw — ανάκληση συγκατάθεσης = διαγραφή λογαριασμού (204· 403 key_mismatch· 429 Retry-After).
import { api } from './client'

export type PhotoStatus = 'available' | 'suspended' | 'unavailable'
export type Me = { arm: string; avatar_id: string | null; photo_available: boolean; photo_status: PhotoStatus }

export const getMe = () => api.get<Me>('/me')
export const updateMe = (avatar_id: string) => api.patch<Me>('/me', { avatar_id })
export const withdraw = (accessKey: string) => api.post<void>('/me/withdraw', { access_key: accessKey })
