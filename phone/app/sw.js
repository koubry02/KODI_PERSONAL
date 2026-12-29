// Keeps the app on the phone: it opens at once and without internet. Posters are
// kept too, the oldest going first. The TV's line never passes here.
// It also shows the notifications (js/news.js): what comes in is sealed.
//
// It stays an ordinary script, not a module: phones ask for it the way the version
// they have says, and one that cannot load would keep them on that version for ever.
// tools/pack.sh puts seal.js, store.js and words.js in place of the next line.
/* PARTS */
const VERSION = "__VERSION__", SHELL = "shell-" + VERSION, PICTURES = "pictures", MOST = 400;
const FILES = ["/", "/app.css", "/js/main.js", "/js/ui.js", "/js/line.js", "/js/seal.js", "/js/store.js", "/js/catalogue.js", "/js/news.js", "/js/words.js", "/js/setup.js", "/js/match.js", "/js/people.js", "/js/links.js", "/lib/jsqr.js",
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

// Apple takes the permission away when nothing is shown, so there is always something.
addEventListener("push", (e) => e.waitUntil((async () => {
  let note = null;
  try { note = (await open((await get("link")).keys, "news", e.data.json().m))?.what; } catch { /* the line below */ }
  const { title, body } = note ? words(note) : { title: "Lune", body: "Something new is out. Open Lune to see it." };
  await registration.showNotification(title, { body, icon: note?.p || "/icons/icon-192.png", badge: "/icons/icon-192.png",
    tag: note ? `${note.id || "hello"}.${note.s || 0}.${note.e || 0}` : "news", data: note && !note.hello ? note : null });
})()));
addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    // Left where the app looks when it comes forward: messages to it can get lost on an iPhone.
    const { at: _at, n: _n, ...title } = e.notification.data || {};
    if (title.id) await put("open", { it: title, t: Date.now() });
    const [there] = await clients.matchAll({ type: "window", includeUncontrolled: true });
    if (!there) return clients.openWindow("/");
    there.postMessage("open");
    return there.focus();
  })());
});
