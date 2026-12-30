// GET /cards — πακέτα του Fridge Fight, ένα ανά ημέρα από τη νυχτερινή εργασία: id, ημέρα, αν άνοιξε, κωδικός της κάρτας
// ([] = άδειο). GET /game/state — ανοιχτές πίστες, κάρτες από ανοιγμένα πακέτα, τι μετρά η σημερινή ημέρα για το αυριανό και πότε έρχεται το επόμενο.
import { api } from './client'

export type Card = { id: string; day: string; opened: boolean; cards: string[] }
export type GameToday = { day: string; meals: number; groups: number }
export type GameState = { levels_open: number; cards: string[]; today: GameToday; next_pack_at: string }

export const listCards = () => api.get<Card[]>('/cards')
export const getGameState = () => api.get<GameState>('/game/state')
/** M03: το πακέτο ανοίγει (idempotent στον server: δεύτερο άνοιγμα δεν μετράει ξανά). */
export const openCard = (id: string) => api.post<Card>(`/cards/${encodeURIComponent(id)}/open`)
