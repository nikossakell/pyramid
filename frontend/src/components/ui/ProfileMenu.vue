<script setup lang="ts">
// Μενού προφίλ στο TopBar (δεξιά): το avatar ανοίγει dropdown με Εμφάνιση, Ρυθμίσεις, Απόρρητο & AI, Το έργο και Έξοδο.
// 2026-12-17: το avatar μένει ορατό και στις σελίδες του μενού, και το μενού ΜΕΝΕΙ ΑΝΟΙΧΤΟ όταν διαλέγεις σελίδα, για
// γρήγορη πλοήγηση από τη μία στην άλλη (η κατάσταση είναι στο ui store, γιατί κάθε σελίδα έχει δικό της TopBar). Η
// τρέχουσα σελίδα σημειώνεται (aria-current). Κλείνει ΜΟΝΟ με κλικ έξω από το μενού, με Esc ή με την Έξοδο.
// Πλήκτρα ↑ ↓ μέσα στο μενού.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter, type RouteLocationRaw } from 'vue-router'
import AvatarBadge from './AvatarBadge.vue'
import Icon from './Icon.vue'
import { useAuthStore } from '@/stores/auth'
import { useMeStore } from '@/stores/me'
import { useUiStore } from '@/stores/ui'
import { menuKeyOf, PROFILE_MENU } from '@/lib/project'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const me = useMeStore()
const ui = useUiStore()
const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const open = computed({ get: () => ui.profileMenuOpen, set: (v: boolean) => { ui.profileMenuOpen = v } })

const currentKey = computed(() => menuKeyOf(route.name, route.query.s))

function items(): HTMLElement[] { return Array.from(root.value?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []) }
async function toggle(): Promise<void> {
  open.value = !open.value
  if (open.value) { await nextTick(); items()[0]?.focus() }
}
function close(refocus = false): void {
  open.value = false
  if (refocus) trigger.value?.focus()
}
function go(to: RouteLocationRaw, key: string): void {
  if (key === currentKey.value) return
  ui.keepProfileMenuOnNextRoute()
  router.push(to)
}
function logout(): void {
  close()
  auth.logout()
  me.clear()
  router.replace({ name: 'login' })
}
function onKey(e: KeyboardEvent): void {
  if (!open.value) return
  if (e.key === 'Escape') { e.preventDefault(); close(true); return }
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
  e.preventDefault()
  const list = items()
  const i = list.indexOf(document.activeElement as HTMLElement)
  list[(i + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length]?.focus()
}
function onOutside(e: PointerEvent): void { if (open.value && !root.value?.contains(e.target as Node)) close() }

function listen(on: boolean): void {
  const fn = on ? document.addEventListener : document.removeEventListener
  fn.call(document, 'pointerdown', onOutside as EventListener)
  fn.call(document, 'keydown', onKey as EventListener)
}
watch(open, listen)
onMounted(() => { if (open.value) listen(true) })                 // ανοιχτό από την προηγούμενη σελίδα
onBeforeUnmount(() => listen(false))
</script>

<template>
  <div ref="root" class="pm">
    <button ref="trigger" type="button" class="trigger" aria-label="Προφίλ" aria-haspopup="menu" :aria-expanded="open" @click="toggle">
      <AvatarBadge :avatar-id="me.avatarId" :size="36" />
      <Icon name="chevron" :size="16" :stroke="2.6" class="caret" :class="{ 'caret--open': open }" />
    </button>
    <Transition name="pm">
    <div v-if="open" class="menu" role="menu" aria-label="Προφίλ">
      <div class="head">
        <AvatarBadge :avatar-id="me.avatarId" :size="40" />
        <span class="who">
          <b>Το προφίλ σου</b>
          <small v-if="me.favouriteFood">Αγαπημένο: {{ me.favouriteFood }}</small>
        </span>
      </div>
      <button v-for="it in PROFILE_MENU" :key="it.key" type="button" role="menuitem" class="item" :class="{ 'item--on': currentKey === it.key }"
              :aria-current="currentKey === it.key ? 'page' : undefined" @click="go(it.to, it.key)">
        <Icon :name="it.icon" :size="20" /><span>{{ it.label }}</span>
        <Icon v-if="currentKey === it.key" name="check" :size="16" :stroke="2.6" class="here" />
      </button>
      <button type="button" role="menuitem" class="item item--exit" @click="logout">
        <Icon name="exit" :size="20" /><span>Έξοδος</span>
      </button>
    </div>
    </Transition>
  </div>
</template>

<style scoped>
.pm { position: relative; margin-left: auto; flex: none; }
.trigger { height: 44px; display: inline-flex; align-items: center; gap: 2px; padding: 0 6px 0 4px; border: 0; border-radius: 999px; background: transparent; color: inherit; }
@media (hover: hover) { .trigger:hover { background: var(--color-navy-2); } }
.caret { transform: rotate(90deg); transition: transform var(--motion) ease; }
.caret--open { transform: rotate(-90deg); }
.menu {
  position: absolute; top: calc(100% + 6px); right: 0; z-index: 60; width: 248px; padding: 6px;
  display: flex; flex-direction: column; gap: 2px; border-radius: 16px;
  background: var(--color-bg); color: var(--color-text);
  box-shadow: 0 0 0 1.5px var(--color-line), 0 18px 36px -16px rgba(13, 18, 32, 0.45); transform-origin: calc(100% - 24px) 0;
}
.pm-enter-active { transition: opacity var(--motion) ease, transform var(--motion) var(--ease-out); }
.pm-leave-active { transition: opacity calc(var(--motion-leave) * 0.7) ease; pointer-events: none; }
.pm-enter-from { opacity: 0; transform: translateY(-6px) scale(0.96); }
.pm-leave-to { opacity: 0; }
.head { display: flex; align-items: center; gap: 10px; padding: 8px 10px 12px; margin-bottom: 4px; border-bottom: 1px solid var(--color-line); }
.who { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.who b { font-weight: 800; font-size: 15px; }
.who small { font-weight: 600; font-size: 13px; color: var(--color-text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.item { display: flex; align-items: center; gap: 12px; min-height: 44px; padding: 0 10px; border: 0; border-radius: 10px; background: transparent; color: inherit; font-weight: 600; font-size: 15px; text-align: left; transition: background-color var(--motion) ease; }
.item:focus-visible { outline: 3px solid var(--color-primary); outline-offset: -3px; }
@media (hover: hover) { .item:hover { background: var(--color-surface); } }
.item--on { background: var(--color-surface); font-weight: 800; }
.here { margin-left: auto; color: var(--color-positive); }
.item--exit { margin-top: 4px; border-top: 1px solid var(--color-line); border-radius: 0 0 10px 10px; padding-top: 4px; }
</style>
