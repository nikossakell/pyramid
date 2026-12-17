// /food-groups, /foods/search και /foods/{id}/about — μόνο κωδικοί, ονόματα και κείμενα σε λέξεις (R1: κανένας αριθμός).
// Το `sort` είναι σειρά εμφάνισης, όχι τιμή θρεπτικού. description_el / offers_el: οθόνη «Κατηγορίες» (ΠΡΟΣΧΕΔΙΟ).
import { api } from './client'

export type FoodGroup = { code: string; label_el: string; shown: boolean; sort: number; description_el?: string; offers_el?: string }
export type Food = { food_id: string; name_el: string; food_group: string }
export type FoodAbout = Food & { about_el: string }

export const getFoodGroups = () => api.get<FoodGroup[]>('/food-groups')
export const searchFoods = (q: string, group?: string) => api.get<Food[]>('/foods/search', { q, group })
export const getFoodAbout = (foodId: string) => api.get<FoodAbout>(`/foods/${encodeURIComponent(foodId)}/about`)
