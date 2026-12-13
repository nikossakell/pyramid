<script setup lang="ts">
// S17 Προφίλ (ΑΛΛΑΞΕ): χωρίς όνομα, ηλικία, ύψος, βάρος ή στόχους. Ανοίγει από το μενού προφίλ του TopBar σε μία από δύο
// ενότητες (?s=appearance | settings), χωρίς πλαϊνή λίστα:
// · Εμφάνιση: avatar (PATCH /me), θέμα (τοπική προτίμηση), «Αγαπημένο φαγητό» (μόνο στη συσκευή, βλ. stores/me).
// · Ρυθμίσεις: γραμμές υποστήριξης (M01), Απόρρητο & AI (S18), πώς σταματάω τη συμμετοχή (M10), ανάκληση συγκατάθεσης
//   και διαγραφή λογαριασμού (WithdrawDialog, Απόφαση 2026-12-13· μετά → /withdrawn, χωρίς επιστροφή).
// Ένα μέγεθος κειμένου για όλους· η μείωση κίνησης ακολουθεί τη ρύθμιση της συσκευής.
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import AvatarBadge from '@/components/ui/AvatarBadge.vue'
import AvatarPicker from '@/components/ui/AvatarPicker.vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import AppButton from '@/components/ui/AppButton.vue'
import Icon from '@/components/ui/Icon.vue'
import LeaveStudyInfo from '@/components/modals/LeaveStudyInfo.vue'
import WithdrawDialog from '@/components/modals/WithdrawDialog.vue'
import { WITHDRAW_BUTTON_COPY } from '@/lib/copy'
import { ApiError } from '@/api/client'
import { FAVOURITE_MAX, useMeStore } from '@/stores/me'
import { useUiStore, type Theme } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const me = useMeStore()
const ui = useUiStore()

const section = computed<'appearance' | 'settings'>(() => (route.query.s === 'settings' ? 'settings' : 'appearance'))
const title = computed(() => (section.value === 'settings' ? 'Ρυθμίσεις' : 'Εμφάνιση'))

const avatarOpen = ref(false)
const leaveOpen = ref(false)
const withdrawOpen = ref(false)
function onWithdrawn(): void { withdrawOpen.value = false; router.replace({ name: 'withdrawn' }) }
const pick = ref<string | null>(me.avatarId)
const saving = ref(false)
const fav = ref(me.favouriteFood)
watch(() => me.favouriteFood, (v) => { fav.value = v })

const THEMES: { v: Theme; label: string }[] = [{ v: 'light', label: 'Φωτεινό' }, { v: 'dark', label: 'Σκοτεινό' }, { v: 'auto', label: 'Αυτόματο' }]

function openAvatar(): void { pick.value = me.avatarId; avatarOpen.value = true }
async function saveAvatar(): Promise<void> {
  if (!pick.value || pick.value === me.avatarId) { avatarOpen.value = false; return }
  saving.value = true
  try {
    await me.setAvatar(pick.value)
    avatarOpen.value = false
  } catch (e) {
    if (!(e instanceof ApiError && (e.status === 401 || e.status === 403))) ui.toast('Δεν αποθηκεύτηκε. Δοκίμασε ξανά όταν έχεις σύνδεση.', 'error')
  } finally {
    saving.value = false
  }
}
function saveFav(): void {
  if (fav.value.trim() === me.favouriteFood) return
  me.setFavouriteFood(fav.value)
  ui.toast(me.favouriteFood ? 'Το κρατάμε μόνο σε αυτή τη συσκευή.' : 'Το σβήσαμε.', 'success')
}
me.load().catch(() => {})
</script>

<template>
  <div class="screen">
    <TopBar :title="title" back :avatar="false" back-to="/today" />
    <main class="screen__body body">
      <template v-if="section === 'appearance'">
        <section class="card-sec" aria-labelledby="sec-avatar">
          <h2 id="sec-avatar" class="legend">Avatar</h2>
          <div class="avatarrow">
            <AvatarBadge :avatar-id="me.avatarId" :size="72" />
            <button type="button" class="outbtn pressable" @click="openAvatar">Άλλαξε avatar</button>
          </div>
        </section>

        <section class="card-sec" aria-labelledby="sec-fav">
          <h2 id="sec-fav" class="legend"><label for="fav-food">Αγαπημένο φαγητό</label></h2>
          <form class="favrow" @submit.prevent="saveFav">
            <input id="fav-food" v-model="fav" class="input" type="text" :maxlength="FAVOURITE_MAX" placeholder="π.χ. παστίτσιο" autocomplete="off" enterkeyhint="done" @blur="saveFav" />
          </form>
          <p class="t-caption muted">Μένει μόνο σε αυτή τη συσκευή. Δεν το βλέπει η ομάδα.</p>
        </section>

        <section class="card-sec" aria-labelledby="sec-theme">
          <h2 id="sec-theme" class="legend">Θέμα</h2>
          <div class="seg" role="radiogroup" aria-labelledby="sec-theme">
            <button v-for="t in THEMES" :key="t.v" type="button" role="radio" class="segbtn" :class="{ 'segbtn--on': ui.prefs.theme === t.v }" :aria-checked="ui.prefs.theme === t.v"
                    @click="ui.setPrefs({ theme: t.v })">{{ t.label }}</button>
          </div>
        </section>
      </template>

      <nav v-else class="more" aria-label="Ρυθμίσεις">
        <button type="button" class="row pressable" @click="ui.helpOpen = true"><span class="t1"><Icon name="phone" :size="20" />Γραμμές υποστήριξης</span><Icon name="chevron" :size="18" /></button>
        <RouterLink to="/privacy" class="row pressable"><span class="t1"><Icon name="shield" :size="20" />Απόρρητο &amp; AI</span><Icon name="chevron" :size="18" /></RouterLink>
        <button type="button" class="row pressable" @click="leaveOpen = true"><span class="t1"><Icon name="info" :size="20" />Πώς σταματάω τη συμμετοχή</span><Icon name="chevron" :size="18" /></button>
        <button type="button" class="row pressable row--danger" @click="withdrawOpen = true"><span class="t1"><Icon name="warning" :size="20" />{{ WITHDRAW_BUTTON_COPY }}</span><Icon name="chevron" :size="18" /></button>
      </nav>
    </main>
    <BottomNav active="none" />

    <BottomSheet :open="avatarOpen" title="Διάλεξε avatar" close-button @close="avatarOpen = false">
      <AvatarPicker v-model="pick" />
      <AppButton :loading="saving" @click="saveAvatar">Εντάξει</AppButton>
    </BottomSheet>
    <LeaveStudyInfo :open="leaveOpen" @close="leaveOpen = false" />
    <WithdrawDialog :open="withdrawOpen" @close="withdrawOpen = false" @withdrawn="onWithdrawn" />
  </div>
</template>

<style scoped>
.body { gap: 14px; padding: 16px 16px 24px; }
@media (min-width: 1024px) { .body { max-width: 640px; padding-top: 28px; padding-bottom: 40px; } }
.card-sec { display: flex; flex-direction: column; gap: 10px; padding: 16px; border-radius: 18px; background: var(--color-surface); }
.legend { font-weight: 800; font-size: 15px; }
.avatarrow { display: flex; align-items: center; gap: 16px; }
.outbtn { height: 44px; border-radius: 14px; border: 2px solid var(--color-ink); background: var(--color-bg); color: inherit; font-weight: 700; font-size: 15px; padding: 0 16px; }
.favrow { display: flex; }
.favrow .input { font-size: 17px; min-height: 52px; }
.seg { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
/* ίδιο περίγραμμα και ίδιο βάρος γραμμάτων σε όλες τις καταστάσεις: τα κουμπιά δεν αλλάζουν μέγεθος όταν επιλέγονται */
.segbtn { height: 44px; border-radius: 12px; border: 2px solid var(--color-absent); background: var(--color-bg); color: inherit; font-size: 14px; font-weight: 700; }
.segbtn--on { background: var(--color-ink); color: var(--color-on-ink); border-color: var(--color-ink); }
.more { border: 1px solid var(--color-line); border-radius: 16px; display: flex; flex-direction: column; overflow: hidden; }
.row { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 56px; padding: 0 14px; border: 0; border-bottom: 1px solid var(--color-line); background: transparent; color: inherit; text-decoration: none; text-align: left; }
.row:last-child { border-bottom: 0; }
.row--danger .t1 { font-weight: 700; }
.t1 { display: inline-flex; align-items: center; gap: 12px; font-weight: 600; font-size: 15px; }
</style>
