/**
 * Διαδρομές και φύλακες. Χωρίς token → S02. Με token και χωρίς onboarding → S03.
 * Οι καταστάσεις 401 / 403 των αιτημάτων οδηγούν σε M09 / S19 / S21 (installApiHandlers, εδώ).
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { installApiHandlers } from '@/api/client'
import { installPageTransitions } from '@/lib/pageTransition'
import { authGuard } from './guard'
import { useAuthStore } from '@/stores/auth'
import { useMeStore } from '@/stores/me'

declare module 'vue-router' {
  interface RouteMeta {
    public?: boolean          // χωρίς token
    offlineText?: string      // κείμενο της C28 OfflineBanner για τη συγκεκριμένη οθόνη (S01δ, S02δ)
    console?: boolean         // κονσόλα ερευνητών (src/admin/guard.ts)
    immersive?: boolean       // μάχη του Fridge Fight: χωρίς SideNav, όλη η οθόνη για το ταμπλό
  }
}

const routes: RouteRecordRaw[] = [
  // Το / είναι η σελίδα υποδοχής (public/landing, σερβίρεται από τον Nginx / το Vite). Αν η εφαρμογή φτάσει εκεί
  // μέσα από τον router (π.χ. εκτός σύνδεσης, από το app shell), πηγαίνει στο S01.
  { path: '/', redirect: '/app' },
  { path: '/app', name: 'splash', component: () => import('@/views/SplashView.vue'), meta: { public: true, offlineText: 'Είσαι εκτός σύνδεσης.' } },
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { public: true, offlineText: 'Είσαι εκτός σύνδεσης. Η είσοδος χρειάζεται ίντερνετ.' } },
  { path: '/onboarding', name: 'onboarding', component: () => import('@/views/OnboardingView.vue') },
  { path: '/today', name: 'today', component: () => import('@/views/TodayView.vue') },
  { path: '/log', name: 'log', component: () => import('@/views/TodayView.vue'), props: { openLog: true } },
  { path: '/log/camera', name: 'camera', component: () => import('@/views/CameraView.vue') },
  { path: '/log/analysis', name: 'analysis', component: () => import('@/views/AnalysisView.vue') },
  { path: '/log/confirm', name: 'confirm', component: () => import('@/views/ConfirmView.vue') },
  { path: '/log/text', name: 'text', component: () => import('@/views/TextLogView.vue') },
  { path: '/log/search', name: 'search', component: () => import('@/views/SearchView.vue') },
  { path: '/log/saved', name: 'saved', component: () => import('@/views/SavedView.vue') },
  { path: '/history', name: 'history', component: () => import('@/views/HistoryView.vue') },
  { path: '/history/meal/:id', name: 'meal', component: () => import('@/views/MealDetailView.vue') },
  { path: '/chat', name: 'chat', component: () => import('@/views/ChatView.vue') },
  { path: '/categories', name: 'categories', component: () => import('@/views/CategoriesView.vue') },
  { path: '/categories/:code', name: 'category', component: () => import('@/views/CategoriesView.vue') },
  // Fridge Fight (S14, S15, M03): κάθε οθόνη lazy· η μηχανή και ο renderer φορτώνουν ΜΟΝΟ με τη μάχη.
  { path: '/cards', name: 'cards', component: () => import('@/views/game/DoorView.vue') },
  { path: '/cards/levels', name: 'cards-levels', component: () => import('@/views/game/LevelsView.vue') },
  { path: '/cards/mine', name: 'cards-mine', component: () => import('@/views/game/MyCardsView.vue') },
  { path: '/cards/play/:level(\\d+)', name: 'cards-play', component: () => import('@/views/game/BattleView.vue'), meta: { immersive: true } },
  { path: '/profile', name: 'profile', component: () => import('@/views/ProfileView.vue') },
  { path: '/privacy', name: 'privacy', component: () => import('@/views/PrivacyView.vue') },
  { path: '/about', name: 'about', component: () => import('@/views/AboutView.vue') },
  { path: '/study-ended', name: 'study-ended', component: () => import('@/views/StudyEndView.vue'), meta: { public: true } },
  { path: '/not-yet', name: 'not-yet', component: () => import('@/views/NotYetOpenView.vue'), meta: { public: true } },
  { path: '/error', name: 'error', component: () => import('@/views/ErrorView.vue'), meta: { public: true } },
  // Κονσόλα ερευνητών: μόνο lazy chunks (src/admin), δικός της φύλακας και δική της συνεδρία (sessionStorage).
  // Η εφαρμογή του παιδιού δεν έχει σύνδεσμο ή κείμενο της κονσόλας. public: δεν τη φυλάει το token του παιδιού.
  {
    path: '/admin', component: () => import('@/admin/ConsoleLayout.vue'), meta: { public: true, console: true },
    children: [
      { path: '', redirect: { name: 'console-alerts' } },
      { path: 'alerts', name: 'console-alerts', component: () => import('@/admin/AlertsView.vue'), meta: { public: true, console: true } },
      { path: 'alerts/:id', name: 'console-alert', component: () => import('@/admin/AlertDetailView.vue'), meta: { public: true, console: true } },
      { path: 'system', name: 'console-system', component: () => import('@/admin/SystemStatusView.vue'), meta: { public: true, console: true } },
      { path: 'withdrawals', name: 'console-withdrawals', component: () => import('@/admin/WithdrawalsView.vue'), meta: { public: true, console: true } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/app' },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
  // Ο Βοηθός ανοίγει στο τελευταίο μήνυμα: την κύλιση την κάνει η ίδια η οθόνη (ChatView), όχι ο router.
  scrollBehavior: (to) => (to.name === 'chat' ? false : { top: 0 }),
})

router.beforeEach(async (to) => to.meta.console ? (await import('@/admin/guard')).enterConsole(to) : authGuard(to, useAuthStore()))

installPageTransitions(router)

// S20β: αποτυχία φόρτωσης chunk ή απρόβλεπτο σφάλμα πλοήγησης → γενικό σφάλμα («Δεν φταις εσύ»).
router.onError(() => { router.replace({ name: 'error' }).catch(() => {}) })

installApiHandlers({
  token: () => useAuthStore().token,
  onUnauthorized: () => useAuthStore().expire(),                 // M09
  onStudyEnded: () => {
    useAuthStore().logout()
    useMeStore().clear()
    router.replace({ name: 'study-ended' })                        // S19, σε οποιοδήποτε αίτημα
  },
  onNotYetAvailable: () => router.replace({ name: 'not-yet' }),  // S21
})
