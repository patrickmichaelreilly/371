// Lets the app work offline. The app's own files are fetched when it is installed; each piece of music is kept once it has been opened.

self.importScripts('./sw-assets.js');

const SHELL = `shell-${self.assetsManifest.version}`;
const MUSIC = 'data-v1';   // the name the first version of the app used, so music it kept stays
const isMusic = path => path.endsWith('.json.gz');
// Named by their content, or changed only with a new version of this worker: no need to ask the network again.
const isFixed = path => path.includes('/_framework/') || path.includes('/js/verovio/');

self.addEventListener('install', e => e.waitUntil((async () => {
  const cache = await caches.open(SHELL);
  await cache.addAll(self.assetsManifest.assets
    .filter(a => !isMusic(a.url) && !a.url.endsWith('sw.js'))
    .map(a => new Request(a.url, { integrity: a.hash, cache: 'no-cache' })));
  await self.skipWaiting();
})()));

self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const name of await caches.keys()) if (name !== SHELL && name !== MUSIC) await caches.delete(name);
  await self.clients.claim();
  await renewMusic();
})()));

/** Fetches again the kept music that this version has corrected, and leaves the rest alone. */
async function renewMusic() {
  const cache = await caches.open(MUSIC);
  const hashes = new Map(self.assetsManifest.assets.map(a => [new URL(a.url, self.registration.scope).pathname, a.hash]));
  for (const request of await cache.keys()) {
    const now = hashes.get(new URL(request.url).pathname), kept = await cache.match(request);
    if (!now || !kept) continue;
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', await kept.arrayBuffer()));
    if (now === `sha256-${btoa(String.fromCharCode(...digest))}`) continue;
    // Without a connection the old copy is still better than none.
    try {
      const response = await fetch(request.url, { cache: 'no-cache' });
      if (response.ok) await cache.put(request, response);
    } catch { return; }
  }
}

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  if (isMusic(url.pathname)) e.respondWith(keptFirst(e.request, MUSIC, true));
  else if (isFixed(url.pathname)) e.respondWith(keptFirst(e.request, SHELL, false));
  else e.respondWith(freshFirst(e.request));
});

async function keptFirst(request, name, keep) {
  const cache = await caches.open(name), kept = await cache.match(request);
  if (kept) return kept;
  const response = await fetch(request);
  if (keep && response.ok) await cache.put(request, response.clone());
  return response;
}

async function freshFirst(request) {
  try { return await fetch(request); }
  catch (offline) {
    const cache = await caches.open(SHELL);
    const kept = await cache.match(request.mode === 'navigate' ? 'index.html' : request, { ignoreSearch: true });
    if (kept) return kept;
    throw offline;
  }
}
