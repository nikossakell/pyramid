// /me: ομάδα, avatar, photo_status, αγαπημένο φαγητό. Φορτώνεται μετά την είσοδο· ξαναφορτώνεται πριν από τη φωτογραφία (S05).
// «Αγαπημένο φαγητό» (Απόφαση 2026-12-17): στο προφίλ στον server, ίδιο σε κάθε συσκευή (όχι πια localStorage). Είναι
// food_id του καταλόγου με περιγραφή σε λέξεις (about_el, χωρίς αριθμούς) και μπαίνει ΜΙΑ φορά (S03, ή S17 αν
// παραλείφθηκε). Η παλιά τιμή της συσκευής (pyramid.favourite_food) σβήνεται.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getMe, updateMe, type Me } from '@/api/me'

const LEGACY_FAV_KEY = 'pyramid.favourite_food'
function dropLegacy(): void { try { localStorage.removeItem(LEGACY_FAV_KEY) } catch { /* ignore */ } }
dropLegacy()

export const useMeStore = defineStore('me', () => {
  const me = ref<Me | null>(null)
  const loading = ref(false)

  const photoStatus = computed(() => me.value?.photo_status ?? 'unavailable')
  const avatarId = computed(() => me.value?.avatar_id ?? null)
  const favourite = computed(() => me.value?.favourite_food ?? null)
  /** Όνομα του αγαπημένου φαγητού ('' αν δεν έχει οριστεί). */
  const favouriteFood = computed(() => favourite.value?.name_el ?? '')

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
    me.value = await updateMe({ avatar_id: avatarId })
  }

  /** Μία φορά: ο server απαντά 409 favourite_already_set σε δεύτερη, διαφορετική τιμή. */
  async function setFavourite(foodId: string): Promise<void> {
    me.value = await updateMe({ favourite_food_id: foodId })
  }

  /** Το γεύμα έχει το αγαπημένο φαγητό; */
  function isFavourite(foodIds: readonly (string | null)[]): boolean {
    const id = favourite.value?.food_id
    return !!id && foodIds.includes(id)
  }

  function clear(): void {
    me.value = null
    dropLegacy()
  }

  return { me, loading, photoStatus, avatarId, favourite, favouriteFood, load, setAvatar, setFavourite, isFavourite, clear }
})
