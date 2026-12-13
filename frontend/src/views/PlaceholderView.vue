<script setup lang="ts">
// Tab «Κάρτες» (S14, εκτός φάσης): ουδέτερη οθόνη, κείμενο placeholder. Ο Βοηθός (S13) είναι η ChatView.
// Κάρτες (Άλμπουμ, ΜΟΝΟ στυλ): άδειες βαθουλωτές θέσεις με λουκέτο (χωρίς όνομα ή σιλουέτα) και «Πώς κερδίζω κάρτες».
// Καμία ψεύτικη κάρτα: η συλλογή περιμένει τον εγκεκριμένο κατάλογο καρτών.
import { useRouter } from 'vue-router'
import Icon from '@/components/ui/Icon.vue'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'

const router = useRouter()
</script>

<template>
  <div class="screen">
    <TopBar title="Κάρτες" />
    <main class="screen__body album">
      <ul class="deck" aria-label="Θέσεις καρτών">
        <li v-for="n in 5" :key="n" class="recess"><Icon name="lock" :size="22" :stroke="2" /><span class="visually-hidden">Κλειδωμένη κάρτα</span></li>
      </ul>
      <p class="t-body lead">[*Αυτή η ενότητα δεν είναι διαθέσιμη ακόμα.]</p>
      <section class="howto" aria-labelledby="howto-h">
        <h2 id="howto-h" class="t-title">Πώς κερδίζω κάρτες</h2>
        <ul>
          <li><i><Icon name="camera" :size="16" :stroke="2" /></i>Καταγράφεις τα γεύματά σου</li>
          <li><i><Icon name="fruit" :size="16" :stroke="2" /></i>Δοκιμάζεις ποικιλία</li>
          <li><i><Icon name="check" :size="16" :stroke="2.6" /></i>Ολοκληρώνεις αποστολές</li>
        </ul>
        <small>[*κριτήρια από τους κανόνες καρτών]</small>
      </section>
      <button type="button" class="cta pressable" @click="router.push('/log')"><Icon name="plus" :size="22" :stroke="3" />Κατέγραψε ένα γεύμα</button>
    </main>
    <BottomNav active="cards" />
  </div>
</template>

<style scoped>
.album { gap: 14px; padding-top: 16px; }
.deck { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.recess:nth-child(n + 4) { display: none; }
.recess { height: 146px; border-radius: 14px; background: var(--color-surface); box-shadow: inset 0 3px 8px rgba(13, 18, 32, 0.12); display: grid; place-items: center; color: var(--color-absent); }
.lead { text-align: center; font-weight: 600; color: var(--color-text-muted); }
.howto { border-radius: 16px; background: var(--color-surface); padding: 16px; display: flex; flex-direction: column; gap: 10px; }
.howto .t-title { font-size: calc(22px * var(--text-scale)); }
.howto ul { display: flex; flex-direction: column; gap: 8px; }
.howto li { display: flex; align-items: center; gap: 10px; font-weight: 600; font-size: calc(15px * var(--text-scale)); line-height: 1.3; }
.howto i { width: 28px; height: 28px; border-radius: 8px; background: var(--color-bg); display: grid; place-items: center; flex: none; font-style: normal; }
.howto small { font-weight: 500; font-size: calc(12.5px * var(--text-scale)); color: var(--color-text-muted); }
.cta { min-height: 58px; width: 100%; border-radius: 16px; border: 0; background: var(--color-primary); color: var(--color-on-primary); font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(23px * var(--text-scale)); line-height: 1; display: flex; align-items: center; justify-content: center; gap: 8px; }
/* expanded: μία στήλη 560 στο κέντρο της περιοχής περιεχομένου· οι θέσεις του άλμπουμ σε 5 στήλες */
@media (min-width: 1024px) {
  .screen__body { justify-content: center; align-items: center; }
  .screen__body > * { width: 100%; max-width: 560px; }
  .album { padding-top: 32px; justify-content: flex-start; }
  .album > .deck { max-width: 760px; grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .recess:nth-child(n + 4) { display: grid; }
}
</style>
