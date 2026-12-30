<script setup lang="ts">
// S11 Αποθηκεύτηκε (ΚΡΑΤΑ): «Καταγράφηκε!», «Το μεσημεριανό σου είχε όσπρια.» [*πρότυπο] από τα food_groups του
// /meals/confirm (ή από το πρόχειρο όταν μπήκε στην ουρά). Η κάρτα δεν απονέμεται εδώ.
// 2026-12-17: «Θέλεις να μάθεις κάτι για αυτό το γεύμα;» → Βοηθός με έτοιμη ερώτηση για τα φαγητά του γεύματος, που
// στέλνεται αμέσως (?ask=). Αν το γεύμα είχε το αγαπημένο φαγητό (?fav=1): μικρή, διακριτική ετικέτα. Τα εικονίδια
// ομάδων ανοίγουν την οθόνη της κατηγορίας.
// Ταπ (2026-12-17, docs/mascot.md): state="save" με τις διακριτές ομάδες του γεύματος (σειρά καταλόγου, έως 3)· ίδια
// αντίδραση για κάθε φαγητό. Το κείμενο και η λίστα ομάδων μένουν ορατά· η πλοήγηση δεν περιμένει το animation.
// Fridge Fight (2026-12-23): μετά την πρώτη καταγραφή της ημέρας, μία γραμμή «Άνοιξε η πίστα …» (όταν ο server δίνει
// περισσότερες ανοιχτές πίστες από όσες ανακοινώθηκαν). Τα δεδομένα των πιστών φορτώνουν μόνο τότε (lazy).
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import AppButton from '@/components/ui/AppButton.vue'
import Icon from '@/components/ui/Icon.vue'
import TapMascot from '@/components/mascot/TapMascot.vue'
import { slotLabel, type MealSlot } from '@/api/meals'
import { useLogStore } from '@/stores/log'
import { useMealsStore } from '@/stores/meals'
import { useGameStore } from '@/stores/game'
import { GAME, fill } from '@/lib/copy'

const route = useRoute()
const router = useRouter()
const log = useLogStore()
const meals = useMealsStore()

const slot = computed(() => (route.query.slot as MealSlot) ?? 'lunch')
const queued = computed(() => route.query.queued === '1')
const codes = computed(() => String(route.query.groups ?? '').split(',').filter(Boolean))
const groups = computed(() => meals.shownGroups.filter((g) => codes.value.includes(g.code)))     // σειρά καταλόγου
const groupCodes = computed(() => groups.value.map((g) => g.code))
const sentence = computed(() => {
  const l = groups.value.map((g) => g.label_el.toLowerCase())
  const s = slotLabel(slot.value).toLowerCase()
  if (!l.length) return `Το ${s} σου καταγράφηκε.`
  if (l.length === 1) return `Το ${s} σου είχε ${l[0]}.`
  return `Το ${s} σου είχε ${l.slice(0, -1).join(', ')} και ${l[l.length - 1]}.`
})

const favourite = computed(() => route.query.fav === '1')
const foods = computed(() => String(route.query.foods ?? '').split('|').map((f) => f.trim()).filter(Boolean))

function list(xs: string[]): string {
  return xs.length <= 1 ? xs.join('') : `${xs.slice(0, -1).join(', ')} και ${xs[xs.length - 1]}`
}
/** Η έτοιμη ερώτηση για τον Βοηθό [*προς έγκριση]. Χωρίς ονόματα: γενική ερώτηση για τις ομάδες του γεύματος. */
const question = computed(() => {
  const names = foods.value.slice(0, 4).map((f) => f.toLowerCase())
  if (names.length) return `Πες μου περισσότερα για ${names.length === 1 ? 'το φαγητό' : 'τα φαγητά'} ${list(names.map((n) => `«${n}»`))}: τι θρεπτικές ουσίες μπορεί να ${names.length === 1 ? 'έχει' : 'έχουν'};`
  const l = groups.value.map((g) => g.label_el.toLowerCase())
  if (l.length) return `Πες μου περισσότερα για ${list(l)}: τι θρεπτικές ουσίες μπορεί να έχουν;`
  return 'Πες μου περισσότερα για το γεύμα μου: τι θρεπτικές ουσίες μπορεί να έχει;'
})
function askAbout(): void { router.replace({ name: 'chat', query: { ask: question.value } }) }

const openedLevel = ref('')
async function announceLevel(): Promise<void> {
  if (queued.value) return
  const game = useGameStore()
  if (!(await game.refresh())) return
  const n = game.levelsOpen
  if (n <= 1 || n <= game.local.announced) return
  game.markAnnounced(n)
  const { level } = await import('@/game/levels')
  openedLevel.value = fill(GAME.levels.opened_today, { name: level(n).name_el })
}

onMounted(() => {
  log.start()        // το πρόχειρο τελείωσε· η εικόνα και το κείμενο ξεχνιούνται
  void announceLevel().catch(() => {})
})
</script>

<template>
  <div class="screen">
    <TopBar :avatar="false" />
    <main class="screen__body body">
      <TapMascot state="save" :groups="groupCodes" :size="160" />
      <h2 class="t-display big" role="status">Καταγράφηκε!</h2>
      <p class="lead">{{ sentence }}</p>
      <p v-if="favourite" class="fav" data-test="fav-label"><Icon name="heart" :size="16" :stroke="2.4" />Έι! Αυτό ήταν το αγαπημένο σου! Τοππππ!!!</p>
      <p v-if="queued" class="t-label muted">Θα σταλεί μόλις συνδεθείς ξανά.</p>
      <p v-if="openedLevel" class="t-label" data-test="level-opened">{{ openedLevel }}</p>
      <ul v-if="groups.length" class="groups" aria-label="Ομάδες τροφίμων σε αυτό το γεύμα">
        <li v-for="g in groups" :key="g.code">
          <RouterLink :to="{ name: 'category', params: { code: g.code } }" class="g pressable" :aria-label="`${g.label_el}: δες την κατηγορία`">
            <span class="gico"><Icon :name="g.code" :size="26" :stroke="1.9" /></span>
            <span class="t-caption glbl">{{ g.label_el }}</span>
          </RouterLink>
        </li>
      </ul>
    </main>
    <footer class="screen__footer foot">
      <AppButton variant="secondary" icon="chat" @click="askAbout">Θέλεις να μάθεις κάτι για αυτό το γεύμα;</AppButton>
      <AppButton @click="router.replace({ name: 'today' })">Τέλος</AppButton>
    </footer>
  </div>
</template>

<style scoped>
.body { align-items: center; text-align: center; gap: 20px; padding: 24px 20px; justify-content: center; }
.big { font-size: calc(34px * var(--text-scale)); }
.lead { font-size: calc(18px * var(--text-scale)); line-height: 1.45; }
.groups { display: flex; flex-wrap: wrap; justify-content: center; gap: 14px; }
.g { display: flex; flex-direction: column; align-items: center; gap: 5px; width: 72px; color: inherit; text-decoration: none; border-radius: 16px; }
.fav { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px; background: var(--color-bg-alt); color: var(--color-text); font-weight: 700; font-size: calc(13.5px * var(--text-scale)); }
.fav :deep(svg) { color: var(--color-primary); }
.gico { width: 52px; height: 52px; border-radius: 16px; background: var(--color-positive); color: #fff; display: flex; align-items: center; justify-content: center; }
.glbl { font-weight: 600; }
/* expanded: κάρτα 480 px στο κέντρο (dialog), όχι πλήρης οθόνη */
@media (min-width: 1024px) {
  .body { flex: 0 0 auto; max-width: 480px; margin-inline: auto; margin-top: auto; padding: 48px 32px 24px; border: 1px solid var(--color-line); border-bottom: 0; border-radius: 24px 24px 0 0; box-shadow: var(--shadow-card); }
  .foot { max-width: 480px; margin-inline: auto; margin-bottom: auto; padding: 0 32px 32px; border: 1px solid var(--color-line); border-top: 0; border-radius: 0 0 24px 24px; box-shadow: var(--shadow-card); }
}
</style>
