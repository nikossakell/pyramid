<script setup lang="ts">
// C03 TopBar ως «εξώφυλλο» του άλμπουμ (κατεύθυνση Β): ναυτικό μπλε, τίτλος Extra Condensed κεφαλαία. Ρίζα (χωρίς πίσω):
// το σήμα σε λευκό ετικετάκι πάνω αριστερά. Προαιρετικό πίσω βέλος, avatar (→ S17), πάντα HelpButton (R7).
// Slot «row»: αντικαθιστά τον τίτλο στη γραμμή (π.χ. επιλογή γεύματος στο S08). Default slot: περιεχόμενο κάτω από τη
// γραμμή μέσα στο εξώφυλλο (tabs, μεγάλος τίτλος, λωρίδα αυτοκόλλητων). tone='dark' για κάμερα. Safe-area πάνω εδώ.
import { useRouter } from 'vue-router'
import HelpButton from './HelpButton.vue'
import Icon from './Icon.vue'
import AvatarBadge from './AvatarBadge.vue'
import { useMeStore } from '@/stores/me'

const props = withDefaults(defineProps<{ title?: string; back?: boolean; avatar?: boolean; tone?: 'cover' | 'dark' | 'light'; backTo?: string }>(),
  { title: '', back: false, avatar: true, tone: 'cover' })
const router = useRouter()
const me = useMeStore()

function goBack(): void {
  if (props.backTo) router.push(props.backTo)
  else if (window.history.length > 1) router.back()
  else router.push({ name: 'today' })
}
</script>

<template>
  <header class="topbar" :class="{ 'topbar--dark': tone === 'dark' }">
    <div class="in">
      <div class="row">
        <button v-if="back" type="button" class="iconbtn iconbtn--back" aria-label="Πίσω" @click="goBack"><Icon name="back" :size="24" :stroke="2.4" /></button>
        <span v-else-if="tone !== 'dark'" class="mark-tag"><img src="/logo-mark.svg" alt="" width="26" height="35" /></span>
        <slot name="row"><h1 class="title">{{ title }}</h1></slot>
        <button v-if="avatar" type="button" class="iconbtn iconbtn--avatar" aria-label="Προφίλ και ρυθμίσεις" @click="router.push({ name: 'profile' })">
          <AvatarBadge :avatar-id="me.avatarId" :size="36" />
        </button>
        <HelpButton />
      </div>
      <slot />
    </div>
  </header>
</template>

<style scoped>
.topbar { flex: none; background: var(--color-navy); color: #fff; padding-top: var(--safe-top); }
.topbar--dark { background: #000; }
.in { display: flex; flex-direction: column; gap: 10px; padding: 0 12px 0 16px; }
.in:has(> :nth-child(2)) { padding-bottom: 14px; }
.row { display: flex; align-items: center; gap: 10px; min-height: 56px; }
.title {
  flex: 1; min-width: 0; font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase;
  font-size: calc(34px * var(--text-scale)); line-height: 1; letter-spacing: 0.005em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  padding-top: 3px;
}
/* Το σήμα σε λευκό τετράγωνο ετικετάκι, ελαφρά στραβά κολλημένο (ίδιο με την κατεύθυνση Α) */
.mark-tag { width: 42px; height: 42px; flex: none; border-radius: 10px; background: #fff; display: grid; place-items: center; transform: rotate(-4deg); box-shadow: 0 3px 8px -3px rgba(0, 0, 0, 0.5); }
.mark-tag img { width: 26px; height: auto; }
.iconbtn { width: 44px; height: 44px; border: 0; background: transparent; border-radius: 999px; color: inherit; display: inline-flex; align-items: center; justify-content: center; padding: 0; flex: none; }
.iconbtn--back { margin-left: -10px; }
@media (hover: hover) { .iconbtn:hover { background: var(--color-navy-2); } }
/* medium: το εξώφυλλο σε όλο το πλάτος, το περιεχόμενό του στη στήλη των 640 */
@media (min-width: 600px) and (max-width: 1023.98px) {
  .topbar { max-width: none; margin: 0; }
  .in { max-width: var(--content-max-medium); margin: 0 auto; }
}
/* expanded: το εξώφυλλο απλώνεται σε όλο το πλάτος της σελίδας· το περιεχόμενό του ευθυγραμμίζεται με το σώμα (1200).
   Το σήμα και το avatar ζουν στο SideNav. HelpButton πάντα δεξιά (R7). */
@media (min-width: 1024px) {
  .topbar { max-width: none; margin: 0; }
  .in { max-width: var(--content-max-expanded); margin: 0 auto; padding: 0 32px; }
  .in:has(> :nth-child(2)) { padding-bottom: 16px; }
  .row { min-height: var(--header-height); gap: 14px; }
  .title { font-size: calc(40px * var(--text-scale)); }
  .mark-tag, .iconbtn--avatar { display: none; }
}
</style>
