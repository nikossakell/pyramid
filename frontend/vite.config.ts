import { defineConfig, searchForWorkspaceRoot, type Plugin, type Rollup } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'
import { existsSync, readFileSync } from 'node:fs'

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

/** Face gate: sha256 από το backend/ai_pipeline/vision/face_gate_params.json (κοινή πηγή με τον server), μόνο αν το
 *  scripts/sync_models.sh έχει αντιγράψει το .onnx· αλλιώς ''. */
const FACE_PARAMS = fileURLToPath(new URL('../backend/ai_pipeline/vision/face_gate_params.json', import.meta.url))
function faceGateSha256(): string {
  const params = JSON.parse(readFileSync(FACE_PARAMS, 'utf-8'))
  const present = existsSync(new URL(`./public/models/face_gate/${params.model_file}`, import.meta.url))
  return present && /^[0-9a-f]{64}$/.test(params.sha256) ? params.sha256 : ''
}

/** Εγκατεστημένη έκδοση του onnxruntime-web: μπαίνει στο όνομα του cache, ώστε νέο JS να μη βρει παλιό wasm. */
function ortVersion(): string {
  return JSON.parse(readFileSync(new URL('./node_modules/onnxruntime-web/package.json', import.meta.url), 'utf-8')).version
}

/** Fridge Fight: ό,τι χρειάζονται οι οθόνες του παιχνιδιού για να ανοίξουν εκτός σύνδεσης (chunks, CSS, atlas, SVG). Ξεκινά
 *  από τα chunks των src/views/game/*.vue και ακολουθεί τα στατικά imports. Μπαίνει στο sw.js (precache-game). */
function gameAssets(bundle: Rollup.OutputBundle): string[] {
  const out = new Set<string>()
  const add = (file: string): void => {
    const c = bundle[file]
    if (!c || c.type !== 'chunk' || out.has(file)) return
    out.add(file)
    c.viteMetadata?.importedCss.forEach((f) => out.add(f))
    c.viteMetadata?.importedAssets.forEach((f) => out.add(f))
    c.imports.forEach(add)
  }
  for (const [file, c] of Object.entries(bundle))
    if (c.type === 'chunk' && /\/src\/views\/game\/[^/]+\.vue$/.test(c.facadeModuleId ?? '')) add(file)
  return [...out].map((f) => `/${f}`).sort()
}

/** Το service worker (src/sw/sw.js) βγαίνει ως dist/sw.js με την έκδοση του build, ώστε κάθε build να ανοίγει νέο cache
 *  του app shell. Δεν είναι στο public/ για να μην αντιγράφεται απείραχτο. */
function serviceWorker(): Plugin {
  const version = `${JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8')).version}-${Date.now().toString(36)}`
  const src = fileURLToPath(new URL('./src/sw/sw.js', import.meta.url))
  return {
    name: 'pyramid-service-worker',
    apply: 'build',
    generateBundle(_options, bundle) {
      const sha = foodGateSha256()
      if (!sha) this.warn('food gate model missing: run scripts/sync_models.sh (photo will be unavailable)')
      const faceSha = faceGateSha256()
      if (!faceSha) this.warn('face gate model missing: run scripts/sync_models.sh (photo will be unavailable)')
      const game = gameAssets(bundle)
      if (!game.length) this.error('Fridge Fight assets not found for sw.js (src/views/game/*.vue)')
      const source = readFileSync(src, 'utf-8').replaceAll('__SW_VERSION__', version)
        .replaceAll('__FOOD_GATE_SHA256__', sha).replaceAll('__FACE_GATE_SHA256__', faceSha)
        .replaceAll('__ORT_VERSION__', ortVersion()).replaceAll('__GAME_ASSETS__', game.join(','))
      this.emitFile({ type: 'asset', fileName: 'sw.js', source })
    },
  }
}

/** Η σελίδα υποδοχής (public/landing/index.html) σερβίρεται στο / και στο dev server / preview, όπως στον Nginx.
 *  Η εφαρμογή ξεκινά από το /app. */
function landingAtRoot(): Plugin {
  const rewrite = (req: { url?: string }, _res: unknown, next: () => void): void => {
    if (req.url === '/' || req.url?.startsWith('/?')) req.url = '/landing/index.html'
    next()
  }
  return {
    name: 'pyramid-landing-at-root',
    configureServer(server) { server.middlewares.use(rewrite) },
    configurePreviewServer(server) { server.middlewares.use(rewrite) },
  }
}

export default defineConfig({
  plugins: [landingAtRoot(), vue(), serviceWorker()],
  publicDir: 'public',
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  optimizeDeps: { exclude: ['onnxruntime-web'] },            // αλλιώς το dev server δεν βρίσκει το wasm
  server: {
    port: 5173,
    // Το face_gate_params.json είναι έξω από το frontend/ (κοινή πηγή με τον server): μόνο αυτό το αρχείο επιπλέον.
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), FACE_PARAMS] },
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
  build: { outDir: 'dist', sourcemap: false },
})
