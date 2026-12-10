// /me: ομάδα, avatar, photo_status. Φορτώνεται μετά την είσοδο· ξαναφορτώνεται πριν από τη φωτογραφία (S05).
// «Αγαπημένο φαγητό» (στη θέση ενός username): ελεύθερο κείμενο του παιδιού, ΜΟΝΟ σε αυτή τη συσκευή (localStorage).
// Δεν στέλνεται στον server και δεν είναι δεδομένο της μελέτης· σβήνει με την Έξοδο.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getMe, updateMe, type Me } from '@/api/me'

const FAV_KEY = 'pyramid.favourite_food'
export const FAVOURITE_MAX = 40
function readFav(): string { try { return localStorage.getItem(FAV_KEY) ?? '' } catch { return '' } }

export const useMeStore = defineStore('me', () => {
  const me = ref<Me | null>(null)
  const loading = ref(false)
  const favouriteFood = ref(readFav())

  const photoStatus = computed(() => me.value?.photo_status ?? 'unavailable')
  const avatarId = computed(() => me.value?.avatar_id ?? null)

  async function load(force = false): Promise<Me | null> {
    if (me.value && !force) return me.value
    loading.value = true
    try {
      me.value = await getMe()
    } finally {
      loading.value = false
    }
    return me.value
  }

  async function setAvatar(avatarId: string): Promise<void> {
    me.value = await updateMe(avatarId)
  }

  function setFavouriteFood(text: string): void {
    favouriteFood.value = text.trim().slice(0, FAVOURITE_MAX)
    try {
      if (favouriteFood.value) localStorage.setItem(FAV_KEY, favouriteFood.value)
      else localStorage.removeItem(FAV_KEY)
    } catch { /* ignore */ }
  }

  function clear(): void {
    me.value = null
    setFavouriteFood('')
  }

  return { me, loading, photoStatus, avatarId, favouriteFood, load, setAvatar, setFavouriteFood, clear }
})
