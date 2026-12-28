// Keeps the app on the phone: it opens at once and without internet. Posters are
// kept too, the oldest going first. The TV's line never passes here.
const VERSION = "__VERSION__", SHELL = "shell-" + VERSION, PICTURES = "pictures", MOST = 400;
const FILES = ["/", "/app.css", "/js/main.js", "/js/ui.js", "/js/line.js", "/js/seal.js", "/js/store.js", "/js/catalogue.js", "/lib/jsqr.js",
  "/fonts/figtree.woff2", "/fonts/figtree-ext.woff2", "/icons/splash.svg", "/icons/icon-192.png", "/manifest.webmanifest"];

addEventListener("install", (e) => e.waitUntil((async () => {
  await (await caches.open(SHELL)).addAll(FILES.map((f) => new Request(f, { cache: "reload" })));
  await skipWaiting();
})()));
addEventListener("activate", (e) => e.waitUntil((async () => {
  for (const name of await caches.keys()) if (name.startsWith("shell-") && name !== SHELL) await caches.delete(name);
  await clients.claim();
})()));

async function image(request) {
  const box = await caches.open(PICTURES), had = await box.match(request.url);
  if (had) return had;
  let answer;
  try { answer = await fetch(request.url, { mode: "cors", credentials: "omit", referrerPolicy: "no-referrer" }); } catch { return fetch(request); }
  if (answer.ok) {
    const copy = answer.clone();
    box.put(request.url, copy).then(async () => {
      if (Math.random() > 0.05) return;
      const keys = await box.keys();
      for (const old of keys.slice(0, Math.max(0, keys.length - MOST))) await box.delete(old);
    }).catch(() => {});
  }
  return answer;
}
addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (url.origin !== location.origin) { if (e.request.destination === "image") e.respondWith(image(e.request)); return; }
  if (url.pathname === "/live" || url.pathname.startsWith("/splash/")) return;
  e.respondWith(caches.open(SHELL).then(async (shell) => (await shell.match(e.request.mode === "navigate" ? "/" : url.pathname)) || fetch(e.request)));
});
