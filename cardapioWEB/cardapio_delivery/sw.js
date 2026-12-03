/* Service worker: guarda a tela para abrir sem internet. Dados (Firebase, CEP, mapas) nunca são guardados. */
const CACHE = 'emporio-cardapio_delivery-v1';
const SHELL = ['./index-arquivo-unico.html', '../cardapio-nuvem.js', '../icones/icon-192.png', '../icones/icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('emporio-cardapio_delivery-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== self.location.origin) return;   // outros serviços: sem cache
  e.respondWith(fetch(e.request).then(r => { const copia = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copia)); return r; })
    .catch(() => caches.match(e.request).then(r => r || (e.request.mode === 'navigate' ? caches.match('./index-arquivo-unico.html') : Response.error()))));
});
