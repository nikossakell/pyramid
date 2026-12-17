<script setup lang="ts">
// C02 BottomNav (Άλμπουμ): ναυτικό μπλε, 4 tabs + κεντρικό κουμπί καταγραφής σαν πορτοκαλί αυτοκόλλητο που ξεχωρίζει.
// Ενεργό = pill πορτοκαλί με μαύρο εικονίδιο και κείμενο 800 (όχι μόνο χρώμα).
// Bubble στο «Βοηθός» με τις απαντήσεις που ήρθαν όσο το παιδί ήταν σε άλλη σελίδα (chat store, 2026-12-17).
import { RouterLink } from 'vue-router'
import Icon from './Icon.vue'
import { useChatStore } from '@/stores/chat'
const chat = useChatStore()

withDefaults(defineProps<{ active?: 'today' | 'history' | 'chat' | 'cards' | 'none'; badge?: boolean }>(), { active: 'none', badge: false })
const tabs = [
  { key: 'today', to: '/today', label: 'Σήμερα', icon: 'home' },
  { key: 'history', to: '/history', label: 'Ιστορικό', icon: 'history' },
] as const
const tabs2 = [
  { key: 'chat', to: '/chat', label: 'Βοηθός', icon: 'chat' },
  { key: 'cards', to: '/cards', label: 'Κάρτες', icon: 'cards' },
] as const
</script>

<template>
  <nav class="nav" aria-label="Κύρια πλοήγηση">
    <RouterLink v-for="t in tabs" :key="t.key" :to="t.to" class="tab" :class="{ 'tab--active': active === t.key }" :aria-current="active === t.key ? 'page' : undefined">
      <span class="pill"><Icon :name="t.icon" :size="22" /></span>
      <span class="label">{{ t.label }}</span>
    </RouterLink>
    <RouterLink to="/log" class="tab tab--log" aria-label="Νέα καταγραφή">
      <span class="fab"><Icon name="plus" :size="28" :stroke="2.8" /></span>
      <span class="label">Καταγραφή</span>
    </RouterLink>
    <RouterLink v-for="t in tabs2" :key="t.key" :to="t.to" class="tab" :class="{ 'tab--active': active === t.key }" :aria-current="active === t.key ? 'page' : undefined">
      <span class="pill">
        <Icon :name="t.icon" :size="22" />
        <span v-if="t.key === 'cards' && badge" class="badge" aria-label="Νέες κάρτες" />
        <span v-if="t.key === 'chat' && chat.unread > 0" class="count" data-test="chat-unread"
              :aria-label="chat.unread === 1 ? 'Νέο μήνυμα' : `${chat.unread} νέα μηνύματα`">{{ chat.unread > 9 ? '9+' : chat.unread }}</span>
      </span>
      <span class="label">{{ t.label }}</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.nav { position: sticky; bottom: 0; z-index: 20; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); align-items: start; height: calc(84px + var(--safe-bottom)); padding: 6px 6px calc(20px + var(--safe-bottom)); background: var(--color-navy); flex: none; }
.tab { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; height: 56px; text-decoration: none; color: var(--color-on-navy-muted); -webkit-tap-highlight-color: transparent; }
.tab--active { color: #fff; }
.pill { position: relative; width: 56px; height: 30px; border-radius: 999px; display: flex; align-items: center; justify-content: center; transition: background-color var(--motion) ease; }
.tab--active .pill { background: var(--color-primary); color: var(--color-on-primary); }
.label { font-size: calc(12.5px * var(--text-scale)); font-weight: 700; line-height: 1; white-space: nowrap; }
.tab--log { justify-content: flex-end; gap: 4px; color: #fff; }
.tab--log .label { font-weight: 800; }
.fab {
  width: 58px; height: 58px; margin-top: -30px; border-radius: 18px; background: var(--color-primary); color: var(--color-on-primary);
  display: grid; place-items: center; transform: rotate(-6deg); box-shadow: 0 0 0 4px var(--color-navy), 0 8px 16px -6px rgba(0, 0, 0, 0.5);
  transition: transform 160ms var(--ease-out);
}
.tab--log:active .fab { transform: rotate(-6deg) scale(0.95); }
.count { position: absolute; top: -5px; right: 4px; min-width: 20px; height: 20px; padding: 0 5px; border-radius: 999px; background: var(--color-primary); color: var(--color-on-primary); border: 2px solid var(--color-navy); font-size: 11px; font-weight: 800; line-height: 16px; text-align: center; }
.tab--active .count { background: #fff; }
.badge { position: absolute; top: 0; right: 10px; width: 12px; height: 12px; border-radius: 999px; background: var(--color-secondary); border: 2px solid var(--color-navy); }
/* expanded: το SideNav (App.vue) παίρνει τη θέση του */
@media (min-width: 1024px) { .nav { display: none; } }
</style>
