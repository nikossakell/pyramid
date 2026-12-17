<script setup lang="ts">
// S18 Απόρρητο & AI (ΚΡΑΤΑ): πλήρης σελίδα με κύλιση. Μεταβλητές: D1 (φωτογραφία, κείμενο του mockups_delta §3),
// D8 {retention_copy} και D10 (κείμενο κινδύνου) μένουν placeholders μέχρι την απόφαση.
// 2026-12-17: ίδιο ύφος με το Προφίλ (Εμφάνιση / Ρυθμίσεις): ενότητες ως κάρτες surface με τίτλο 800, ίδιο πλάτος και
// κενά, avatar ορατό στο TopBar (γρήγορη πλοήγηση από το μενού προφίλ). Ανοίγει μόνο από το μενού προφίλ.
import { ref } from 'vue'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import Icon from '@/components/ui/Icon.vue'
import LeaveStudyInfo from '@/components/modals/LeaveStudyInfo.vue'
import { PRIVACY_PHOTO_APPROVAL, PRIVACY_PHOTO_COPY } from '@/lib/copy'

const leaveOpen = ref(false)
const AI_LINES = [
  'Είναι πρόγραμμα AI, όχι άνθρωπος.',
  'Μπορεί να κάνει λάθη.',
  'Δεν είναι γιατρός.',
  'Απαντά μόνο από εγκεκριμένες πηγές και σου δείχνει από πού.',
  'Τα μηνύματά σου δεν τα διαβάζει κανείς την ώρα που γράφεις.',
]
</script>

<template>
  <div class="screen">
    <TopBar title="Απόρρητο & AI" back back-to="/today" />
    <main class="screen__body body">
      <section id="keep" class="card-sec" aria-labelledby="pv-keep">
        <h2 id="pv-keep" class="legend"><Icon name="lock" :size="18" />Τι κρατάμε</h2>
        <p class="txt">Τα γεύματα που επιβεβαιώνεις, με έναν κωδικό και όχι με το όνομά σου.</p>
      </section>
      <section id="photos" class="card-sec" aria-labelledby="pv-photos">
        <h2 id="pv-photos" class="legend"><Icon name="camera" :size="18" />Φωτογραφίες</h2>
        <p class="txt strong">{{ PRIVACY_PHOTO_COPY }}</p>
        <p class="t-caption muted">{{ PRIVACY_PHOTO_APPROVAL }}</p>
      </section>
      <section id="retention" class="card-sec" aria-labelledby="pv-retention">
        <h2 id="pv-retention" class="legend"><Icon name="clock" :size="18" />Πόσο τα κρατάμε</h2>
        <p class="txt strong">[*διάρκεια τήρησης, D8]</p>
        <p class="t-caption muted">[*να οριστεί μία τιμή από την ομάδα]</p>
      </section>
      <section id="ai" class="card-sec" aria-labelledby="pv-ai">
        <h2 id="pv-ai" class="legend"><Icon name="sparkle" :size="18" />Ο βοηθός AI</h2>
        <ul class="bullets"><li v-for="l in AI_LINES" :key="l">{{ l }}</li></ul>
        <div class="risk">
          <span class="strong">Αν γράψεις κάτι που δείχνει κίνδυνο</span>
          <span class="txt">[*εγκεκριμένο κείμενο από την Επιτροπή Ηθικής, D10]</span>
        </div>
      </section>
      <section id="about" class="card-sec" aria-labelledby="pv-about">
        <h2 id="pv-about" class="legend"><Icon name="info" :size="18" />Σχετικά με το PYRAMID</h2>
        <p class="txt">Privacy-preserving Youth-oriented Reward-based AI Monitoring of Intake and Diet</p>
        <p class="txt">Πιλοτική ερευνητική μελέτη του Αριστοτελείου Πανεπιστημίου Θεσσαλονίκης και του Πανεπιστημίου Μακεδονίας.</p>
        <dl class="dl">
          <div><dt class="t-caption muted strong">Ερευνητική ομάδα</dt><dd class="txt">[*στοιχεία επικοινωνίας]</dd></div>
          <div><dt class="t-caption muted strong">Υπεύθυνος Προστασίας Δεδομένων ΑΠΘ</dt><dd class="txt"><a href="mailto:data.protection@auth.gr" class="mail">data.protection@auth.gr</a></dd></div>
        </dl>
      </section>
      <nav class="more" aria-label="Συμμετοχή">
        <button type="button" class="row pressable" @click="leaveOpen = true"><span class="t1"><Icon name="info" :size="20" />Πώς σταματάω τη συμμετοχή</span><Icon name="chevron" :size="18" /></button>
      </nav>
    </main>
    <BottomNav active="none" />
    <LeaveStudyInfo :open="leaveOpen" @close="leaveOpen = false" />
  </div>
</template>

<style scoped>
/* ίδιες τιμές με το ProfileView */
.body { gap: 14px; padding: 16px 16px 24px; }
@media (min-width: 1024px) { .body { max-width: 640px; padding-top: 28px; padding-bottom: 40px; } }
.card-sec { display: flex; flex-direction: column; gap: 8px; padding: 16px; border-radius: 18px; background: var(--color-surface); }
.legend { display: inline-flex; align-items: center; gap: 8px; font-weight: 800; font-size: 15px; }
.txt { font-size: calc(15px * var(--text-scale)); line-height: 1.45; }
.strong { font-weight: 700; }
.bullets { list-style: disc; padding-left: 20px; display: flex; flex-direction: column; gap: 6px; font-size: calc(15px * var(--text-scale)); line-height: 1.45; }
.risk { background: var(--color-bg); border-radius: 14px; padding: 12px 14px; display: flex; flex-direction: column; gap: 4px; font-size: calc(14px * var(--text-scale)); }
.dl { display: flex; flex-direction: column; gap: 10px; margin: 0; }
.dl dd { margin: 0; }
.mail { font-weight: 600; }
.more { border: 1px solid var(--color-line); border-radius: 16px; display: flex; flex-direction: column; overflow: hidden; }
.row { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 56px; padding: 0 14px; border: 0; background: transparent; color: inherit; text-align: left; }
.t1 { display: inline-flex; align-items: center; gap: 12px; font-weight: 600; font-size: 15px; }
</style>
