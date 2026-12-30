<script setup lang="ts">
// «Το έργο» (/about): τι είναι το PYRAMID, ποιοι συνεργάζονται, από πού έρχονται οι πληροφορίες, σε ποιον γράφεις. Ανοίγει από
// το μενού προφίλ και το υποσέλιδο. Ίδιο ύφος με το Απόρρητο: ενότητες σε κάρτες surface. Τα στοιχεία είναι στο lib/project.ts.
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import AppFooter from '@/components/ui/AppFooter.vue'
import Icon from '@/components/ui/Icon.vue'
import { PARTNERS, PROJECT_FULL_NAME, SOURCES } from '@/lib/project'
</script>

<template>
  <div class="screen">
    <TopBar title="Το έργο" back back-to="/today" />
    <main class="screen__body body">
      <section class="intro" aria-labelledby="ab-what">
        <h2 id="ab-what" class="t-display">Μια μελέτη για το φαγητό, μαζί με παιδιά που αθλούνται</h2>
        <p class="t-body">Το PYRAMID είναι πιλοτική ερευνητική μελέτη με παιδιά και εφήβους από αθλητικές ακαδημίες. Εσύ καταγράφεις τι έφαγες. Εμείς μαθαίνουμε αν μια τέτοια εφαρμογή βοηθά τα παιδιά να προσέχουν ποιες ομάδες τροφίμων τρώνε, χωρίς θερμίδες και χωρίς βαθμούς.</p>
        <p class="t-caption muted">{{ PROJECT_FULL_NAME }}</p>
      </section>

      <section class="card-sec" aria-labelledby="ab-who">
        <h2 id="ab-who" class="legend"><Icon name="user" :size="18" />Ποιοι συνεργάζονται</h2>
        <ul class="partners">
          <li v-for="p in PARTNERS" :key="p.id">
            <a :href="p.url" target="_blank" rel="noopener noreferrer" class="partner pressable">
              <span class="plate"><img :src="p.logo" alt="" :width="p.width" :height="p.height" :class="`logo logo--${p.id}`" /></span>
              <span class="pname">{{ p.name }}</span>
            </a>
          </li>
        </ul>
      </section>

      <section class="card-sec" aria-labelledby="ab-src">
        <h2 id="ab-src" class="legend"><Icon name="search" :size="18" />Από πού ξέρουμε όσα σου λέμε</h2>
        <p class="txt">Τις πληροφορίες για τα φαγητά δεν τις βγάζει από το μυαλό του το AI. Έρχονται από αυτές τις πηγές:</p>
        <ul class="sources">
          <li v-for="s in SOURCES" :key="s.short">
            <a :href="s.url" target="_blank" rel="noopener noreferrer" class="sname">{{ s.name }}</a>
            <span class="txt muted">{{ s.use }}</span>
          </li>
        </ul>
      </section>

      <section class="card-sec" aria-labelledby="ab-contact">
        <h2 id="ab-contact" class="legend"><Icon name="mail" :size="18" />Επικοινωνία</h2>
        <dl class="dl">
          <div><dt class="t-caption muted strong">Ερευνητική ομάδα</dt><dd class="txt">[*στοιχεία επικοινωνίας]</dd></div>
          <div><dt class="t-caption muted strong">Υπεύθυνος Προστασίας Δεδομένων ΑΠΘ</dt><dd class="txt"><a href="mailto:data.protection@auth.gr" class="mail">data.protection@auth.gr</a></dd></div>
        </dl>
      </section>
    </main>
    <AppFooter />
    <BottomNav active="none" />
  </div>
</template>

<style scoped>
.body { gap: 14px; padding: 16px 16px 24px; }
@media (min-width: 1024px) { .screen > .body { max-width: 900px; padding-top: 28px; padding-bottom: 40px; } }
.intro { display: flex; flex-direction: column; gap: 10px; padding: 4px 0 8px; max-width: 65ch; }
.card-sec { display: flex; flex-direction: column; gap: 10px; padding: 16px; border-radius: 18px; background: var(--color-surface); }
.legend { display: inline-flex; align-items: center; gap: 8px; font-weight: 800; font-size: 15px; }
.txt { font-size: calc(15px * var(--text-scale)); line-height: 1.45; }
.strong { font-weight: 700; }
.partners { display: grid; gap: 10px; }
@media (min-width: 600px) { .partners { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.partner { height: 100%; display: flex; flex-direction: column; border-radius: 14px; overflow: hidden; background: var(--color-bg); text-decoration: none; }
.plate { height: 128px; display: grid; place-items: center; padding: 14px; background: #fff; }
.logo { width: auto; max-width: 100%; }
.logo--auth { height: 72px; }
.logo--uom { height: 98px; }
.pname { padding: 10px 14px 12px; font-weight: 700; font-size: calc(15px * var(--text-scale)); line-height: 1.35; }
.sources { display: flex; flex-direction: column; }
.sources li { display: flex; flex-direction: column; gap: 2px; padding: 10px 0; border-top: 1px solid var(--color-line); }
.sname { align-self: flex-start; font-weight: 700; font-size: calc(15px * var(--text-scale)); line-height: 1.4; padding: 4px 0; text-underline-offset: 3px; }
.dl { display: flex; flex-direction: column; gap: 10px; margin: 0; }
.dl dd { margin: 0; }
.mail { font-weight: 600; }
</style>
