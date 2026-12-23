// GET / PATCH /me — μόνο {arm, avatar_id, photo_available, photo_status, favourite_food}.
// favourite_food (Απόφαση 2026-12-17): στο προφίλ στον server, ίδιο σε κάθε συσκευή· food_id του καταλόγου (όχι ελεύθερο
//   κείμενο) με περιγραφή σε λέξεις (about_el). Μπαίνει ΜΙΑ φορά (409 favourite_already_set).
// Ανάκληση συγκατάθεσης: όχι από την εφαρμογή (2026-12-22)· μόνο από την κονσόλα (POST /admin/participants/{id}/withdraw).
// POST /me/help-message — μήνυμα του παιδιού προς την ομάδα, μόνο με το help_token ενός μηνύματος υποστήριξης του /ask
//   (201· 403 invalid_token· 404 κλειστό· 409 already_sent· 410 expired· 429 help_limit).
import { api } from './client'
import type { FoodAbout } from './foods'

export type PhotoStatus = 'available' | 'suspended' | 'unavailable'
export type Me = { arm: string; avatar_id: string | null; photo_available: boolean; photo_status: PhotoStatus; favourite_food?: FoodAbout | null }
export type MeUpdate = { avatar_id?: string | null; favourite_food_id?: string }

export const getMe = () => api.get<Me>('/me')
export const updateMe = (patch: MeUpdate) => api.patch<Me>('/me', patch)
export const sendHelpMessage = (token: string, text: string) =>
  api.post<{ sent: true }>('/me/help-message', { token, text })
