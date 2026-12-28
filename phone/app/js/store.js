// What the phone keeps between visits: IndexedDB, because it also holds the
// keys as objects that cannot be read back, not even by this page.
let db;
const ready = () => (db ||= new Promise((good, bad) => {
  const ask = indexedDB.open("lune", 1);
  ask.onupgradeneeded = () => ask.result.createObjectStore("kv");
  ask.onsuccess = () => good(ask.result);
  ask.onerror = () => { db = null; bad(ask.error); };
}));
const run = async (mode, work) => {
  const base = await ready();
  return new Promise((good, bad) => {
    const t = base.transaction("kv", mode), ask = work(t.objectStore("kv"));
    t.oncomplete = () => good(ask?.result);
    t.onerror = t.onabort = () => bad(t.error);
  });
};
export const get = (key) => run("readonly", (s) => s.get(key)).catch(() => undefined);
export const put = (key, value) => run("readwrite", (s) => s.put(value, key)).catch((e) => console.warn("not kept", key, e));
export const clear = () => run("readwrite", (s) => s.clear()).catch(() => {});
