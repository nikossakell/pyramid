<script setup lang="ts">
// Κατηγορίες φαγητών (Απόφαση 2026-12-17). /categories: όλες οι ομάδες με εικονίδιο και μια γραμμή περιγραφής.
// /categories/:code: τι είναι η ομάδα, τι προσφέρει στον οργανισμό (σε λέξεις, χωρίς αριθμούς, R1) και τα φαγητά της
// όπως τα βρίσκει το παιδί στην αναζήτηση της καταγραφής· «Κατέγραψε» ανοίγει την αναζήτηση στην ίδια ομάδα.
// Ανοίγει από το SideNav, από τη «Σήμερα» και από τα εικονίδια ομάδων (Σήμερα, Ιστορικό, γεύμα). Κείμενα [*διαιτολόγος].
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import AppFooter from '@/components/ui/AppFooter.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Icon from '@/components/ui/Icon.vue'
import FoodSticker from '@/components/album/FoodSticker.vue'
import { ApiError, OFFLINE } from '@/api/client'
import { useCatalogStore } from '@/stores/catalog'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const catalog = useCatalogStore()
const ui = useUiStore()

const code = computed(() => (typeof route.params.code === 'string' ? route.params.code : null))
const current = computed(() => (code.value ? catalog.group(code.value) : null))
const foods = computed(() => (code.value ? catalog.foods[code.value] ?? null : null))
const failed = ref(false)
const tilt = (n: number) => (n % 3 === 0 ? -5 : n % 3 === 1 ? 4 : -2)

async function load(): Promise<void> {
  failed.value = false
  try {
    await catalog.loadGroups()
    if (code.value) await catalog.loadFoods(code.value)
  } catch (e) {
    failed.value = true
    if (!(e instanceof ApiError && (e.status === OFFLINE || e.status === 401 || e.status === 403))) ui.toast('Δεν φορτώθηκαν οι κατηγορίες. Δοκίμασε ξανά σε λίγο.', 'error')
  }
}
onMounted(load)
watch(code, load)
watch(() => ui.online, (on) => { if (on && failed.value) load() })
</script>

<template>
  <div class="screen">
    <TopBar :title="current ? current.label_el : 'Κατηγορίες'" :back="!!code" back-to="/categories" />
    <main class="screen__body body">
      <!-- μία κατηγορία -->
      <template v-if="code">
        <section v-if="current" class="hero card-sec" :aria-labelledby="`cat-${current.code}`">
          <span class="bigico"><Icon :name="current.code" :size="40" :stroke="1.9" /></span>
          <div class="herotxt">
            <h2 :id="`cat-${current.code}`" class="t-display">{{ current.label_el }}</h2>
            <p v-if="current.description_el" class="t-body">{{ current.description_el }}</p>
          </div>
        </section>
        <section v-if="current?.offers_el" class="card-sec offers" aria-labelledby="cat-offers">
          <h3 id="cat-offers" class="legend"><Icon name="sparkle" :size="18" />Τι δίνει στον οργανισμό σου</h3>
          <p class="t-body">{{ current.offers_el }}</p>
        </section>
        <section class="card-sec" aria-labelledby="cat-foods">
          <div class="foodshead">
            <h3 id="cat-foods" class="legend">Φαγητά της κατηγορίας</h3>
            <RouterLink v-if="current" :to="{ name: 'search', query: { group: current.code } }" class="logbtn pressable"><Icon name="plus" :size="18" :stroke="2.6" />Κατέγραψε</RouterLink>
          </div>
          <ul v-if="foods && foods.length" class="foods">
            <li v-for="(f, n) in foods" :key="f.food_id" class="food">
              <FoodSticker :name="f.name_el" :group="f.food_group" :size="36" :tilt="tilt(n)" />
              <span>{{ f.name_el }}</span>
            </li>
          </ul>
          <p v-else-if="foods" class="t-caption muted">Δεν υπάρχουν ακόμα φαγητά σε αυτή την κατηγορία.</p>
          <p v-else-if="failed" class="t-caption muted">Χρειάζεται σύνδεση για να φανούν τα φαγητά.</p>
          <p v-else class="t-caption muted" aria-busy="true">Φορτώνουν…</p>
        </section>
        <EmptyState v-if="!current && catalog.groups.length" icon="plate" text="Αυτή η κατηγορία δεν υπάρχει.">
          <button type="button" class="chip" @click="router.replace('/categories')">Όλες οι κατηγορίες</button>
        </EmptyState>
      </template>

      <!-- όλες οι κατηγορίες -->
      <template v-else>
        <p class="t-body muted intro">Κάθε φαγητό ανήκει σε μια κατηγορία. Διάλεξε μία για να δεις τι δίνει στον οργανισμό σου και ποια φαγητά έχει.</p>
        <ul class="cats">
          <li v-for="g in catalog.groups" :key="g.code">
            <RouterLink :to="{ name: 'category', params: { code: g.code } }" class="cat pressable">
              <span class="ico" :class="{ 'ico--on': g.shown }"><Icon :name="g.code" :size="26" :stroke="1.9" /></span>
              <span class="cattxt"><b>{{ g.label_el }}</b><span v-if="g.description_el">{{ g.description_el }}</span></span>
              <Icon name="chevron" :size="18" />
            </RouterLink>
          </li>
        </ul>
        <EmptyState v-if="failed && !catalog.groups.length" icon="offline" text="Χρειάζεται σύνδεση για να φανούν οι κατηγορίες." />
      </template>
    </main>
    <AppFooter />
    <BottomNav active="none" />
  </div>
</template>

<style scoped>
.body { gap: 14px; padding: 16px 16px 24px; }
@media (min-width: 1024px) { .body { max-width: 760px; padding-top: 28px; padding-bottom: 40px; } }
.card-sec { display: flex; flex-direction: column; gap: 10px; padding: 16px; border-radius: 18px; background: var(--color-surface); }
.legend { display: inline-flex; align-items: center; gap: 8px; font-weight: 800; font-size: 15px; }
.intro { padding: 0 2px; }
.hero { flex-direction: row; align-items: flex-start; gap: 14px; }
.bigico { width: 68px; height: 68px; flex: none; border-radius: 20px; display: grid; place-items: center; background: var(--color-positive); color: #fff; transform: rotate(-4deg); }
.herotxt { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.herotxt .t-display { font-size: calc(28px * var(--text-scale)); }
.offers .t-body { font-weight: 600; }
.foodshead { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.logbtn { display: inline-flex; align-items: center; gap: 6px; height: 40px; padding: 0 14px; border-radius: 12px; background: var(--color-primary); color: var(--color-on-primary); font-weight: 800; font-size: 14px; text-decoration: none; flex: none; }
.foods { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
.food { display: flex; align-items: center; gap: 10px; min-height: 52px; padding: 6px 10px 6px 6px; border-radius: 14px; background: var(--color-bg); font-weight: 600; font-size: calc(14px * var(--text-scale)); line-height: 1.25; }
.cats { display: flex; flex-direction: column; gap: 8px; }
.cat { display: flex; align-items: center; gap: 12px; min-height: 68px; padding: 10px 12px; border-radius: 16px; background: var(--color-surface); color: var(--color-text); text-decoration: none; }
@media (hover: hover) { .cat:hover { background: var(--color-bg-alt); filter: none; } }
.ico { width: 48px; height: 48px; flex: none; border-radius: 14px; display: grid; place-items: center; background: var(--color-bg); color: var(--color-text-muted); border: 1.5px solid var(--color-line); }
.ico--on { background: var(--color-positive); color: #fff; border: 0; }
.cattxt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.cattxt b { font-weight: 800; font-size: calc(16px * var(--text-scale)); }
.cattxt span { font-size: calc(13px * var(--text-scale)); color: var(--color-text-muted); line-height: 1.35; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
</style>
