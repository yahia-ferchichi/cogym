// CoGym PWA service worker — app-shell caching for installability + offline shell.
const CACHE = "cogym-v46";
const SHELL = [
  "/",
  "/static/app.css",
  "/static/app.js",
  "/manifest.webmanifest",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/static/bodymap.json",        // Explore body map — available offline after install
  "/static/exercises/index.json", // exercise guide index (instructions/muscles)
];

self.addEventListener("install", (event) => {
  // Cache the core shell; tolerate any single optional asset failing.
  event.waitUntil(
    caches.open(CACHE).then((c) =>
      Promise.allSettled(SHELL.map((u) => c.add(u)))
    )
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);

  // API calls: always go to network (never serve stale training data).
  if (url.pathname.startsWith("/api/")) {
    return; // default browser behavior
  }

  // App shell: cache-first, fall back to network, then to cached index.
  event.respondWith(
    caches.match(event.request).then((cached) => {
      return (
        cached ||
        fetch(event.request)
          .then((resp) => {
            const copy = resp.clone();
            caches.open(CACHE).then((c) => c.put(event.request, copy)).catch(() => {});
            return resp;
          })
          .catch(() => caches.match("/"))
      );
    })
  );
});
