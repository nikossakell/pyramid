import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import './styles/base.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)

/** Η πρώτη εμφάνιση περιμένει τις γραμματοσειρές (preload στο index.html, το πολύ FONT_WAIT_MS): αλλιώς τα κείμενα
 *  ζωγραφίζονται με τη γραμματοσειρά του συστήματος και αλλάζουν πλάτος όταν έρθουν (layout shift). */
const FONT_WAIT_MS = 800
function fontsReady(): Promise<unknown> {
  const fonts = document.fonts
  if (!fonts?.load) return Promise.resolve()
  const load = Promise.all(['400 1em "Sofia Sans"', '800 1em "Sofia Sans"', 'italic 900 1em "Sofia Sans Extra Condensed"']
    .map((f) => fonts.load(f, 'Αα').catch(() => undefined)))
  return Promise.race([load, new Promise((r) => setTimeout(r, FONT_WAIT_MS))])
}
fontsReady().then(() => app.mount('#app'))

// Service worker μόνο στο production build: cache του app shell, ποτέ του /api/ (πηγή src/sw/sw.js, βγαίνει ως dist/sw.js).
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => undefined)
  })
}
