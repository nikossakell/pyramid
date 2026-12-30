<script setup lang="ts">
// Υποσέλιδο της εφαρμογής: ποιοι κάνουν το έργο (λογότυπα), ενδεικτικές πηγές και μικρό μενού με τις ίδιες σελίδες που έχει το
// μενού προφίλ. Στις σελίδες που διαβάζονται ως το τέλος (Σήμερα, Ιστορικό, Κατηγορίες, Κάρτες, Προφίλ, Απόρρητο, Το έργο)·
// όχι στην καταγραφή, στον Βοηθό και στη μάχη, όπου το κάτω μέρος της οθόνης έχει δουλειά.
// Expanded (≥1024): σκούρο, σε στήλες, και ξεκινά πάντα κάτω από το πρώτο ύψος οθόνης (styles/base.css).
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { menuKeyOf, PARTNERS, PROFILE_MENU, SOURCES } from '@/lib/project'

const route = useRoute()
const current = computed(() => menuKeyOf(route?.name, route?.query.s))
const sources = SOURCES.map((s) => s.short).join(', ')
</script>

<template>
  <footer class="appfoot" data-app-footer>
    <div class="in">
      <div class="logos">
        <a v-for="p in PARTNERS" :key="p.id" :href="p.url" target="_blank" rel="noopener noreferrer" class="plink">
          <img :src="p.logo" :alt="p.name" :width="p.width" :height="p.height" :class="`logo logo--${p.id}`" loading="lazy" />
        </a>
      </div>
      <div class="txt">
        <p>Πιλοτική ερευνητική μελέτη του Αριστοτελείου Πανεπιστημίου Θεσσαλονίκης και του Πανεπιστημίου Μακεδονίας.</p>
        <p class="muted srcline">Πηγές: {{ sources }}.</p>
      </div>
      <nav class="links" aria-label="Σελίδες του προφίλ και του έργου">
        <p class="hd" aria-hidden="true">Σελίδες</p>
        <RouterLink v-for="it in PROFILE_MENU" :key="it.key" :to="it.to" class="lnk" :aria-current="current === it.key ? 'page' : undefined">{{ it.label }}</RouterLink>
      </nav>
      <div class="srcs">
        <p class="hd">Πηγές</p>
        <a v-for="s in SOURCES" :key="s.short" :href="s.url" target="_blank" rel="noopener noreferrer" class="lnk">{{ s.short }}</a>
      </div>
    </div>
  </footer>
</template>

<style scoped>
.appfoot { flex: none; max-width: none; padding: 0; background: var(--color-bg-alt); border-top: 1px solid var(--color-line); }
.in { display: flex; flex-direction: column; gap: 14px; padding: 20px 16px 26px; }
/* Λευκή ετικέτα: τα λογότυπα έχουν σκούρα γράμματα και μένουν ίδια και στο σκοτεινό θέμα */
.logos { align-self: flex-start; display: flex; align-items: center; gap: 18px; padding: 10px 14px; border-radius: 12px; background: #fff; box-shadow: 0 0 0 1px var(--color-line); }
.plink { display: inline-flex; align-items: center; min-height: 44px; border-radius: 6px; }
.logo { width: auto; }
.logo--auth { height: 38px; }
.logo--uom { height: 50px; }
.txt { display: flex; flex-direction: column; gap: 4px; font-size: calc(14px * var(--text-scale)); line-height: 1.45; max-width: 60ch; }
.links { display: flex; flex-wrap: wrap; margin: 0 -10px; }
.hd, .srcs { display: none; }
.lnk { display: inline-flex; align-items: center; min-height: 44px; padding: 0 10px; border-radius: 10px; font-weight: 700; font-size: calc(14px * var(--text-scale)); text-decoration: none; transition: background-color var(--motion) ease; }
.lnk[aria-current='page'] { text-decoration: underline; text-decoration-color: var(--color-primary); text-decoration-thickness: 3px; text-underline-offset: 6px; }
@media (hover: hover) { .lnk:hover { background: var(--color-surface); } }
@media (min-width: 600px) and (max-width: 1023.98px) { .in { max-width: var(--content-max-medium); margin: 0 auto; } }
/* Expanded: εξώφυλλο σαν το SideNav. Αριστερά ποιοι είμαστε, δεξιά δύο στήλες συνδέσμων με κοινή κορυφή. */
@media (min-width: 1024px) {
  .screen > .appfoot { max-width: none; padding: 0; }
  .appfoot { background: var(--color-navy); color: #fff; border-top: 0; }
  .in {
    max-width: var(--content-max-expanded); margin: 0 auto; padding: 44px 32px 40px;
    display: grid; grid-template-columns: minmax(0, 1fr) auto auto; grid-template-rows: auto 1fr; grid-template-areas: 'logos links srcs' 'txt links srcs';
    column-gap: clamp(28px, 5vw, 72px); row-gap: 20px; align-items: start;
  }
  .logos { grid-area: logos; justify-self: start; gap: 26px; padding: 12px 20px; border-radius: 14px; box-shadow: none; }
  .logo--auth { height: 50px; }
  .logo--uom { height: 66px; }
  .txt { grid-area: txt; max-width: 46ch; font-size: calc(15px * var(--text-scale)); line-height: 1.55; color: var(--color-on-navy-muted); }
  .srcline { display: none; }
  .links { grid-area: links; margin: 0; flex-flow: column; align-items: flex-start; }
  .srcs { grid-area: srcs; display: flex; flex-direction: column; align-items: flex-start; }
  .hd { display: block; padding: 0 10px 6px; font-size: calc(14px * var(--text-scale)); color: var(--color-on-navy-muted); }
  .lnk { min-height: 44px; font-size: calc(15px * var(--text-scale)); color: #fff; }
}
@media (min-width: 1024px) and (max-width: 1279.98px) {
  .logos { gap: 16px; padding: 10px 14px; }
  .logo--auth { height: 38px; }
  .logo--uom { height: 50px; }
}
@media (min-width: 1024px) and (hover: hover) { .lnk:hover { background: var(--color-navy-2); } }
</style>
