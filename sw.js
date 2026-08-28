/* TuneSpot service worker — app shell cache */
const CACHE = "tunespot-v1";
const SHELL = ["./", "./index.html", "./manifest.webmanifest"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
  ).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  // never cache API/audio — offline music lives in IndexedDB instead
  if (url.pathname.startsWith("/api/")) return;
  if (e.request.method === "GET" && url.origin === self.location.origin) {
    e.respondWith(caches.match(e.request).then(c => c || fetch(e.request).then(r => {
      if (r.status === 200) { const cp = r.clone(); caches.open(CACHE).then(x => x.put(e.request, cp)); }
      return r;
    }).catch(() => caches.match("./index.html"))));
  }
});
