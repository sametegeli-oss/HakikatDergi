// Uygulama kabuğu + çevrimdışı kapak görseli önbelleği.
// Dergi yazıları ve notlar IndexedDB'de tutulur.
const CACHE = 'hk-shell-v15';
const COVER_CACHE = 'hk-covers-v1';
const MP3_CACHE = 'hk-mp3-v1';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icon.svg', './icon-192.png', './icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== COVER_CACHE && k !== MP3_CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const u = new URL(e.request.url);
  // Çevrimdışı kaydedilen MP3 dosyalarını önbellekten sun
  if (u.pathname.includes('/releases/download/audio-') || u.pathname.endsWith('.mp3')) {
    e.respondWith(
      caches.open(MP3_CACHE).then(c => c.match(e.request, { ignoreSearch: true }).then(hit => hit || fetch(e.request)))
    );
    return;
  }
  // Kapak görselleri: önbellekten hızlı sun, internetsizken de görünür olsun
  if (u.hostname.endsWith('hakikat.com') && u.pathname.includes('/Upload/')) {
    e.respondWith(
      caches.open(COVER_CACHE).then(c => c.match(e.request).then(hit => hit || fetch(e.request).then(r => {
        if (r && (r.ok || r.type === 'opaque')) c.put(e.request, r.clone());
        return r;
      }).catch(() => hit)))
    );
    return;
  }
  if (u.origin !== location.origin || u.pathname.includes('/hk/') || u.pathname.includes('/data/')) return;
  e.respondWith(
    fetch(e.request).then(r => {
      if (r.ok) { const cp = r.clone(); caches.open(CACHE).then(c => c.put(e.request, cp)); }
      return r;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then(r => r || caches.match('./index.html')))
  );
});
