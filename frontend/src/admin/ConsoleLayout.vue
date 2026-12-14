<script setup lang="ts">
// Κέλυφος της κονσόλας: πλοήγηση ανά ρόλο, label + ρόλος (GET /admin/me), προειδοποίηση πριν τη λήξη, Έξοδος.
// Τέλος συνεδρίας (Έξοδος, λήξη, 401) → S02.
import { onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { CONSOLE_TITLE, NAV, ROLE_LABEL, SESSION_WARNING } from './copy'
import { adminApi } from './api'
import { canSee } from './guard'
import { useConsoleSession } from './session'
import './console.css'

const session = useConsoleSession()
const router = useRouter()
const label = ref<string | null>(null)

const links = [
  { name: 'console-alerts', text: NAV.alerts },
  { name: 'console-system', text: NAV.system },
  { name: 'console-suspensions', text: NAV.suspensions },
  { name: 'console-withdrawals', text: NAV.withdrawals },
] as const

onMounted(async () => {
  try { label.value = (await adminApi.me()).label } catch { /* 401: η συνεδρία τελειώνει από το api.ts */ }
})
watch(() => session.active, (on) => { if (!on) router.replace({ name: 'login' }) })

function logout(): void {
  session.end('logout')
}
</script>

<template>
  <div class="console">
    <header class="bar">
      <strong>{{ CONSOLE_TITLE }}</strong>
      <nav class="nav" aria-label="Κονσόλα">
        <template v-for="l in links" :key="l.name">
          <RouterLink v-if="canSee(l.name, session.role)" :to="{ name: l.name }" class="nav__link" active-class="nav__link--on">{{ l.text }}</RouterLink>
        </template>
      </nav>
      <span class="who" data-test="who">{{ label }} · {{ session.role ? ROLE_LABEL[session.role] : '' }}</span>
      <button type="button" @click="logout">{{ NAV.logout }}</button>
    </header>
    <main class="main">
      <div v-if="session.warning" class="notice" role="status" data-test="expiry-warning">{{ SESSION_WARNING(session.minutesLeft) }}</div>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.bar { display: flex; align-items: center; gap: 24px; padding: 10px 24px; background: #24292f; color: #fff; }
.bar button { background: transparent; color: #fff; border-color: #6e7781; }
.bar button:hover { background: #3a4048; }
.nav { display: flex; gap: 4px; flex: 1; }
.nav__link { color: #d0d7de; text-decoration: none; padding: 6px 10px; border-radius: 6px; }
.nav__link:hover { color: #fff; background: #3a4048; }
.nav__link--on { color: #fff; background: #3a4048; font-weight: 600; }
.who { color: #d0d7de; font-size: 13px; }
.main { padding: 24px; max-width: 1280px; margin: 0 auto; }
</style>
