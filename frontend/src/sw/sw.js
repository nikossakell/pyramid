/* PYRAMID service worker: δύο caches.
   SHELL: app shell (HTML, JS, CSS, fonts, icons) και το metadata του food gate. Νέο σε κάθε build.
   MODELS: .onnx και wasm του food gate, και το .onnx του face gate. Το όνομα έχει το sha256 των δύο .onnx και την
   έκδοση του onnxruntime-web, άρα μένει στις ενημερώσεις και σβήνεται μόνο αν αλλάξει κάποιο από αυτά. Το metadata ΔΕΝ μπαίνει εδώ: θα έμενε παλιό μετά από αλλαγή του, με το ίδιο .onnx.
   Τίποτα από το /api/ δεν μπαίνει ποτέ στο cache (ούτε φωτογραφία, ούτε απάντηση με δεδομένα του παιδιού, ούτε
   /api/v1/admin/* και /api/v1/auth/staff/* της κονσόλας: tests/sw.test.ts).
   Το όνομα του cache αλλάζει σε κάθε build (το γράφει το vite.config.ts στη σταθερά VERSION· πηγή: src/sw/sw.js). */
const VERSION = '__SW_VERSION__';
const SHELL = `pyramid-shell-${VERSION}`;
// App shell: /app (start_url του manifest) και /index.html. ΟΧΙ το / (εκεί είναι η σελίδα υποδοχής, public/landing).
const PRECACHE = ['/app', '/index.html', '/manifest.json', '/fonts/fonts.css', '/icons/icon-192.png', '/icons/icon-512.png', '/logo-mark.svg'];
const MODEL_SHA256 = '__FOOD_GATE_SHA256__';            // '' σε build χωρίς μοντέλο: το MODELS δεν γράφεται ούτε σβήνεται
const MODELS_PREFIX = 'pyramid-food-gate-';
const FACE_SHA256 = '__FACE_GATE_SHA256__';             // face gate (face_gate_params.json)· '' σε build χωρίς μοντέλο
const MODELS = `${MODELS_PREFIX}${MODEL_SHA256}-face${FACE_SHA256}-ort__ORT_VERSION__`;
const ONNX = /^\/models\/food_gate\/[^/]+\.onnx$/;
const FACE_ONNX = /^\/models\/face_gate\/[^/]+\.onnx$/;
const WASM = /^\/assets\/ort-wasm-[^/]+\.wasm$/;        // το όνομα έχει hash του περιεχομένου (Vite)
const METADATA = '/models/food_gate/food_gate_metadata.json';
const keep = (k) => k === SHELL || (MODEL_SHA256 ? k === MODELS : k.startsWith(MODELS_PREFIX));

/** Ό,τι μπαίνει στο μόνιμο cache ελέγχεται πρώτα: αν λείπει αρχείο, ο Nginx απαντά 200 με το index.html. */
async function store(req, path, res) {
  const type = res.headers.get('content-type') || '';
  const pinned = ONNX.test(path) ? MODEL_SHA256 : FACE_ONNX.test(path) ? FACE_SHA256 : null;
  if (pinned !== null) {
    if (!MODEL_SHA256 || !pinned) return;
    const body = await res.arrayBuffer();
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', body));
    if (Array.from(digest, (b) => b.toString(16).padStart(2, '0')).join('') !== pinned) return;
    await (await caches.open(MODELS)).put(req, new Response(body, { headers: { 'content-type': 'application/octet-stream' } }));
  } else if (WASM.test(path)) {
    if (MODEL_SHA256 && type.includes('application/wasm')) await (await caches.open(MODELS)).put(req, res);
  } else if (path === METADATA ? type.includes('application/json') : path.startsWith('/assets/') || PRECACHE.includes(path)) {
    await (await caches.open(SHELL)).put(req, res);
  }
}

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(PRECACHE).catch(() => undefined)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => !keep(k)).map((k) => caches.delete(k)))).then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/')) {
    return; // δίκτυο μόνο: ποτέ cache για το API
  }
  if (req.mode === 'navigate') {
    // App shell: δίκτυο πρώτα, αλλιώς το αποθηκευμένο index.html (S04δ, S01δ). Εκτός σύνδεσης κάθε πλοήγηση (και στο /)
    // ανοίγει την εφαρμογή· ο router στέλνει το / στο /app.
    event.respondWith(fetch(req).catch(() => caches.match('/index.html')));
    return;
  }
  event.respondWith(
    caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) event.waitUntil(store(req, url.pathname, res.clone()).catch(() => undefined));
      return res;
    })),
  );
});
