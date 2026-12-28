/* Gradus, service worker: l'app si apre anche senza rete.
   La pagina arriva prima dalla rete (così gli aggiornamenti sono immediati), librerie e caratteri dalla copia salvata.
   I dati non passano di qui: li gestisce l'app. */
const CACHE = 'gradus-v1';
const LIBRERIE = [
  'https://unpkg.com/react@18.3.1/umd/react.production.min.js',
  'https://unpkg.com/react-dom@18.3.1/umd/react-dom.production.min.js',
  'https://unpkg.com/@babel/standalone@7.26.4/babel.min.js',
  'https://cdn.jsdelivr.net/npm/chess.js@0.10.3/chess.js',
  'https://www.gstatic.com/firebasejs/10.12.2/firebase-app-compat.js',
  'https://www.gstatic.com/firebasejs/10.12.2/firebase-auth-compat.js',
  'https://www.gstatic.com/firebasejs/10.12.2/firebase-database-compat.js',
];
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => Promise.all(['./index.html', ...LIBRERIE].map((u) => fetch(u).then((r) => { if (r.ok) return c.put(u, r); }).catch(() => {})))).then(() => self.skipWaiting()));
});
// le altre app stanno sullo stesso indirizzo: si cancellano solo le copie vecchie di Gradus
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith('gradus-') && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
const STATICI = /^https:\/\/(unpkg\.com|cdn\.jsdelivr\.net|www\.gstatic\.com\/firebasejs|fonts\.googleapis\.com|fonts\.gstatic\.com)\//;
self.addEventListener('fetch', (e) => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).then((r) => { if (r.ok) { const cp = r.clone(); caches.open(CACHE).then((c) => c.put('./index.html', cp)); } return r; })
      .catch(() => caches.open(CACHE).then((c) => c.match('./index.html')).then((r) => r || Response.error())));
    return;
  }
  if (STATICI.test(req.url) || (url.origin === location.origin && /\.(png|webmanifest)$/.test(url.pathname))) {
    e.respondWith(caches.open(CACHE).then((c) => c.match(req).then((hit) => hit || fetch(req).then((r) => { if (r.ok || r.type === 'opaque') c.put(req, r.clone()); return r; }))));
  }
});
