<script setup lang="ts">
// SideNav (expanded ≥ 1024 μόνο· αντικαθιστά το C02 BottomNav): 240 px σταθερό αριστερά. Λογότυπο, «+ Καταγραφή» (ίδιο χρώμα
// με το κεντρικό κουμπί του BottomNav), Σήμερα, Ιστορικό, Βοηθός, Κάρτες (ίδια σειρά), και κάτω το Προφίλ με avatar.
// Άλμπουμ: ναυτικό μπλε «εξώφυλλο», λογότυπο με λευκή γραφή (public/logo-full-dark.png). Ενεργό = pill πορτοκαλί + κείμενο 800
// + aria-current="page". Ίδια δεδομένα: badge καρτών από το meals store.
import { RouterLink } from 'vue-router'
import Icon from './Icon.vue'
import AvatarBadge from './AvatarBadge.vue'
import { useMeStore } from '@/stores/me'
import { useMealsStore } from '@/stores/meals'

export type NavKey = 'today' | 'history' | 'chat' | 'cards' | 'profile' | 'log' | 'none'
withDefaults(defineProps<{ active?: NavKey }>(), { active: 'none' })
const me = useMeStore()
const meals = useMealsStore()

const ITEMS = [
  { key: 'today', to: '/today', label: 'Σήμερα', icon: 'home' },
  { key: 'history', to: '/history', label: 'Ιστορικό', icon: 'history' },
  { key: 'chat', to: '/chat', label: 'Βοηθός', icon: 'chat' },
  { key: 'cards', to: '/cards', label: 'Κάρτες', icon: 'cards' },
] as const
</script>

<template>
  <nav class="side" aria-label="Κύρια πλοήγηση">
    <RouterLink to="/today" class="logo" aria-label="PYRAMID, Σήμερα"><img src="/logo-full-dark.png" alt="pyramid" width="172" height="46" class="lockup" /></RouterLink>

    <RouterLink to="/log" class="log pressable" :aria-current="active === 'log' ? 'page' : undefined">
      <Icon name="plus" :size="24" :stroke="2.8" /><span>Καταγραφή</span>
    </RouterLink>

    <ul class="items">
      <li v-for="it in ITEMS" :key="it.key">
        <RouterLink :to="it.to" class="item pressable" :class="{ 'item--active': active === it.key }" :aria-current="active === it.key ? 'page' : undefined">
          <span class="pill">
            <Icon :name="it.icon" :size="22" />
            <span v-if="it.key === 'cards' && meals.unopenedCards > 0" class="newdot" aria-label="Νέες κάρτες" />
          </span>
          <span class="label">{{ it.label }}</span>
        </RouterLink>
      </li>
    </ul>

    <RouterLink to="/profile" class="item item--profile pressable" :class="{ 'item--active': active === 'profile' }" :aria-current="active === 'profile' ? 'page' : undefined">
      <AvatarBadge :avatar-id="me.avatarId" :size="36" />
      <span class="label">Προφίλ</span>
    </RouterLink>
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
.log[aria-current='page'] { transform: rotate(-1.5deg); }
.items { display: flex; flex-direction: column; gap: 4px; }
.item { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 4px 8px; border-radius: 14px; text-decoration: none; color: var(--color-on-navy-muted); }
.item--active { color: #fff; }
@media (hover: hover) { .item:hover { background: var(--color-navy-2); color: #fff; filter: none; } }
.pill { position: relative; width: 56px; height: 32px; border-radius: 999px; display: flex; align-items: center; justify-content: center; flex: none; }
.item--active .pill { background: var(--color-primary); color: var(--color-on-primary); }
.label { font-size: calc(15.5px * var(--text-scale)); font-weight: 600; }
.item--active .label { font-weight: 800; }
/* όχι «.badge»: είναι η root κλάση του AvatarBadge και τα scoped styles πιάνουν και τη ρίζα του παιδιού */
.newdot { position: absolute; top: 1px; right: 10px; width: 12px; height: 12px; border-radius: 999px; background: var(--color-secondary); border: 2px solid var(--color-navy); }
.item--profile { margin-top: auto; padding-left: 10px; border-top: 1px solid var(--color-navy-line); border-radius: 0 0 14px 14px; padding-top: 14px; }
.item--profile.item--active { background: var(--color-navy-2); }
</style>
