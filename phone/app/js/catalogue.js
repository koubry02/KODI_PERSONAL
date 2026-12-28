// Films and series from the same public list the TV's search uses. No key.
const BASE = "https://v3-cinemeta.strem.io";
const KIND = { movie: "movie", show: "series" };
const memory = new Map();

async function get(path, signal) {
  if (memory.has(path)) return memory.get(path);
  const answer = await fetch(BASE + path, { signal });
  if (!answer.ok) throw new Error("catalogue " + answer.status);
  const data = await answer.json();
  if (memory.size > 300) memory.clear();
  memory.set(path, data);
  return data;
}

const secure = (url) => (typeof url === "string" ? url.replace(/^http:/, "https:") : "");
const year = (m) => Number(String(m.releaseInfo || m.year || m.released || "").slice(0, 4)) || 0;

const item = (k, m) => ({
  k, t: String(m.name || ""), y: year(m), im: String(m.imdb_id || m.id || ""),
  p: secure(m.poster), ...(m.background ? { w: secure(m.background) } : {}), ...(m.moviedb_id ? { id: String(m.moviedb_id) } : {}),
});

export const plain = (s) => s.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim();

/** Best matches first: the exact title, then those that start with it, then the rest. */
export async function search(text, signal) {
  const q = encodeURIComponent(text);
  const answers = await Promise.allSettled(["show", "movie"].map((k) => get(`/catalog/${KIND[k]}/top/search=${q}.json`, signal)));
  if (answers.every((a) => a.status === "rejected")) throw answers[0].reason;
  const want = plain(text), found = [];
  answers.forEach((a, i) => (a.value?.metas || []).forEach((m, place) => {
    const it = item(i ? "movie" : "show", m), name = plain(it.t);
    if (!it.t || !it.im.startsWith("tt")) return;
    const rank = name === want ? 0 : name.startsWith(want) ? 1 : (" " + name).includes(" " + want) ? 2 : 3;
    found.push({ it, score: rank * 6 + place + (it.p ? 0 : 8) });
  }));
  return found.sort((a, b) => a.score - b.score).map((f) => f.it).slice(0, 30);
}

export const popular = async (k) => ((await get(`/catalog/${KIND[k]}/top.json`)).metas || []).slice(0, 20).map((m) => item(k, m));

/** All about one title: {item, text, minutes, score, genres, trailer, episodes}. */
export async function details(it) {
  let im = it.im;
  if (!im) {                          // the TV knew only the other number
    for (const near of (await search(it.t)).filter((x) => x.k === it.k && plain(x.t) === plain(it.t)).slice(0, 4)) {
      const m = (await get(`/meta/${KIND[it.k]}/${near.im}.json`)).meta;
      if (m && String(m.moviedb_id) === String(it.id)) { im = near.im; break; }
    }
    if (!im) return null;
  }
  const m = (await get(`/meta/${KIND[it.k]}/${im}.json`)).meta;
  if (!m) return null;
  const now = Date.now();
  return {
    item: { ...item(it.k, { ...m, imdb_id: im }), ...Object.fromEntries(Object.entries(it).filter(([, v]) => v)), im },
    text: String(m.description || ""), runtime: String(m.runtime || ""), score: String(m.imdbRating || ""),
    genres: (m.genres || m.genre || []).slice(0, 3), trailer: m.trailers?.[0]?.source || "",
    out: m.released ? Date.parse(m.released) <= now : true, date: m.released || "",
    episodes: (m.videos || []).filter((v) => v.season > 0 && (v.episode || v.number)).map((v) => ({
      s: v.season, e: v.episode || v.number, t: String(v.name || v.title || ""), text: String(v.overview || v.description || ""),
      p: secure(v.thumbnail), d: v.released || v.firstAired || "", out: !(v.released || v.firstAired) || Date.parse(v.released || v.firstAired) <= now,
    })).sort((a, b) => a.s - b.s || a.e - b.e),
  };
}
