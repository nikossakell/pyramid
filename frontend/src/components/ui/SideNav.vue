<script setup lang="ts">
// SideNav (expanded ≥ 1024 μόνο· αντικαθιστά το C02 BottomNav): 240 px σταθερό αριστερά. Λογότυπο, «+ Καταγραφή» (ίδιο χρώμα
// με το κεντρικό κουμπί του BottomNav), Σήμερα, Ιστορικό, Βοηθός, Κάρτες (ίδια σειρά). Το προφίλ είναι στο μενού του TopBar.
// Άλμπουμ: ναυτικό μπλε «εξώφυλλο», λογότυπο με λευκή γραφή (public/logo-full-dark.png). Ενεργό = pill πορτοκαλί + κείμενο 800
// + aria-current="page". Ίδια δεδομένα: badge καρτών από το meals store.
// 2026-12-17: «Κατηγορίες» (οθόνη κατηγοριών φαγητών) και bubble με τον αριθμό των απαντήσεων του Βοηθού που ήρθαν όσο
// το παιδί ήταν σε άλλη σελίδα (chat store, unread).
import { RouterLink } from 'vue-router'
import Icon from './Icon.vue'
import { useMealsStore } from '@/stores/meals'
import { useChatStore } from '@/stores/chat'

export type NavKey = 'today' | 'history' | 'chat' | 'cards' | 'categories' | 'profile' | 'log' | 'none'
withDefaults(defineProps<{ active?: NavKey }>(), { active: 'none' })
const meals = useMealsStore()
const chat = useChatStore()

const ITEMS = [
  { key: 'today', to: '/today', label: 'Σήμερα', icon: 'home' },
  { key: 'history', to: '/history', label: 'Ιστορικό', icon: 'history' },
  { key: 'chat', to: '/chat', label: 'Βοηθός', icon: 'chat' },
  { key: 'cards', to: '/cards', label: 'Κάρτες', icon: 'cards' },
  { key: 'categories', to: '/categories', label: 'Κατηγορίες', icon: 'plate' },
] as const
</script>

<template>
  <nav class="side" aria-label="Κύρια πλοήγηση">
    <RouterLink to="/today" class="logo" aria-label="PYRAMID, Σήμερα"><img src="/logo-full-dark.png" alt="pyramid" width="172" height="48" class="lockup" /></RouterLink>

    <RouterLink to="/log" class="log pressable" :aria-current="active === 'log' ? 'page' : undefined">
      <Icon name="plus" :size="24" :stroke="2.8" /><span>Καταγραφή</span>
    </RouterLink>

    <ul class="items">
      <li v-for="it in ITEMS" :key="it.key">
        <RouterLink :to="it.to" class="item pressable" :class="{ 'item--active': active === it.key }" :aria-current="active === it.key ? 'page' : undefined">
          <span class="pill">
            <Icon :name="it.icon" :size="22" />
            <span v-if="it.key === 'cards' && meals.unopenedCards > 0" class="newdot" aria-label="Νέο πακέτο" />
            <span v-if="it.key === 'chat' && chat.unread > 0" class="count" data-test="chat-unread"
                  :aria-label="chat.unread === 1 ? 'Νέο μήνυμα' : `${chat.unread} νέα μηνύματα`">{{ chat.unread > 9 ? '9+' : chat.unread }}</span>
          </span>
          <span class="label">{{ it.label }}</span>
        </RouterLink>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
.side { position: fixed; top: 0; left: 0; bottom: 0; width: var(--sidenav-width); display: flex; flex-direction: column; gap: 8px; padding: 22px 16px 20px; background: var(--color-navy); color: #fff; z-index: 40; }
.logo { display: flex; align-items: center; min-height: 56px; padding: 0 6px 18px; text-decoration: none; color: inherit; border-radius: 12px; }
.lockup { width: 172px; height: auto; }
.log {
  display: flex; align-items: center; justify-content: center; gap: 10px; height: 54px; border-radius: 16px; background: var(--color-primary); color: var(--color-on-primary);
  font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(22px * var(--text-scale)); line-height: 1;
  text-decoration: none; margin-bottom: 14px; box-shadow: 0 8px 16px -8px rgba(0, 0, 0, 0.6);
}
.log { transition: transform var(--motion-sheet) var(--ease-out), filter var(--motion) ease; }
.log[aria-current='page'] { transform: rotate(-1.5deg); }
.items { display: flex; flex-direction: column; gap: 4px; }
.item { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 4px 8px; border-radius: 14px; text-decoration: none; color: var(--color-on-navy-muted); transition: background-color var(--motion) ease, color var(--motion) ease, transform 160ms var(--ease-out); }
.item--active { color: #fff; }
@media (hover: hover) { .item:hover { background: var(--color-navy-2); color: #fff; filter: none; } }
.pill { position: relative; width: 56px; height: 32px; border-radius: 999px; display: flex; align-items: center; justify-content: center; flex: none; }
.item--active .pill { background: var(--color-primary); color: var(--color-on-primary); }
.label { font-size: calc(15.5px * var(--text-scale)); font-weight: 700; }
/* όχι «.badge»: είναι η root κλάση του AvatarBadge και τα scoped styles πιάνουν και τη ρίζα του παιδιού */
.count { position: absolute; top: -4px; right: 4px; min-width: 20px; height: 20px; padding: 0 5px; border-radius: 999px; background: var(--color-primary); color: var(--color-on-primary); font-size: 11px; font-weight: 800; line-height: 20px; text-align: center; }
.item--active .count { background: #fff; }
.newdot { position: absolute; top: 1px; right: 10px; width: 12px; height: 12px; border-radius: 999px; background: var(--color-secondary); border: 2px solid var(--color-navy); }
</style>
