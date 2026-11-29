import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'
import { readFileSync } from 'node:fs'

/** sha256 του .onnx από το metadata που αντέγραψε το scripts/sync_models.sh· '' αν λείπει. */
function foodGateSha256(): string {
  try {
    const meta = readFileSync(new URL('./public/models/food_gate/food_gate_metadata.json', import.meta.url), 'utf-8')
    const sha = String(JSON.parse(meta).browser.sha256)
    return /^[0-9a-f]{64}$/.test(sha) ? sha : ''
  } catch {
    return ''
  }
}

/** Εγκατεστημένη έκδοση του onnxruntime-web: μπαίνει στο όνομα του cache, ώστε νέο JS να μη βρει παλιό wasm. */
function ortVersion(): string {
  return JSON.parse(readFileSync(new URL('./node_modules/onnxruntime-web/package.json', import.meta.url), 'utf-8')).version
}

/** Το service worker (src/sw/sw.js) βγαίνει ως dist/sw.js με την έκδοση του build, ώστε κάθε build να ανοίγει νέο cache
 *  του app shell. Δεν είναι στο public/ για να μην αντιγράφεται απείραχτο. */
function serviceWorker(): Plugin {
  const version = `${JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8')).version}-${Date.now().toString(36)}`
  const src = fileURLToPath(new URL('./src/sw/sw.js', import.meta.url))
  return {
    name: 'pyramid-service-worker',
    apply: 'build',
    generateBundle() {
      const sha = foodGateSha256()
      if (!sha) this.warn('food gate model missing: run scripts/sync_models.sh (photo will be unavailable)')
      const source = readFileSync(src, 'utf-8').replaceAll('__SW_VERSION__', version)
        .replaceAll('__FOOD_GATE_SHA256__', sha).replaceAll('__ORT_VERSION__', ortVersion())
      this.emitFile({ type: 'asset', fileName: 'sw.js', source })
    },
  }
}

export default defineConfig({
  plugins: [vue(), serviceWorker()],
  publicDir: 'public',
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  optimizeDeps: { exclude: ['onnxruntime-web'] },            // αλλιώς το dev server δεν βρίσκει το wasm
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
  build: { outDir: 'dist', sourcemap: false },
})
