/**
 * Κατηγορίες τροφίμων (Απόφαση 2026-12-17): οι ομάδες με τα κείμενά τους (GET /food-groups) και τα τρόφιμα κάθε ομάδας
 * (GET /foods/search?group=), ΜΟΝΟ στη μνήμη. Ο κατάλογος δεν αλλάζει κατά τη χρήση: κάθε ομάδα φορτώνεται μία φορά.
 * Οι ομάδες μοιράζονται με το meals store (που τις κρατά και στην cache της συσκευής)· αν η αποθηκευμένη λίστα δεν έχει
 * τα κείμενα (παλιά cache), ξαναφορτώνεται.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getFoodGroups, searchFoods, type Food, type FoodGroup } from '@/api/foods'
import { useMealsStore } from './meals'

export const useCatalogStore = defineStore('catalog', () => {
  const meals = useMealsStore()
  const foods = ref<Record<string, Food[]>>({})
  const pending = new Map<string, Promise<Food[]>>()

  const groups = computed<FoodGroup[]>(() => [...meals.groups].sort((a, b) => a.sort - b.sort))
  const hasTexts = computed(() => meals.groups.length > 0 && meals.groups.every((g) => g.description_el !== undefined))

  async function loadGroups(): Promise<FoodGroup[]> {
    if (!hasTexts.value) meals.groups = await getFoodGroups()
    return groups.value
  }

  function group(code: string): FoodGroup | null {
    return meals.groups.find((g) => g.code === code) ?? null
  }

  async function loadFoods(code: string): Promise<Food[]> {
    if (foods.value[code]) return foods.value[code]
    let p = pending.get(code)
    if (!p) {
      p = searchFoods('', code)
      pending.set(code, p)
    }
    try {
      const list = await p
      foods.value = { ...foods.value, [code]: list }
      return list
    } finally {
      pending.delete(code)
    }
  }

  function clear(): void { foods.value = {} }

  return { groups, hasTexts, foods, loadGroups, group, loadFoods, clear }
})
