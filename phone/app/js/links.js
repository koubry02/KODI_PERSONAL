// A title shared from another app, or a link that was copied: which film or series is it?
// Nothing here goes anywhere but to the catalogue (and to the TV, for a name only a page knows).
import * as catalogue from "./catalogue.js";

const plain = catalogue.plain;
const words = (slug) => decodeURIComponent(slug).replace(/[-_+]+/g, " ").trim();
const NOISE = "official|teaser|trailers?(?: ?\\d)?|main|final|exclusive|first look|sneak peek|clip|featurette|hd|4k|uhd|new|(?:season|series|staffel|saison) ?\\d*|now streaming|only (?:in|on) \\S+|in (?:cinemas|theaters|theatres)|bande[- ]annonce|officielle|vostfr|netflix|hulu|hbo(?: max)?|prime video|amazon|apple tv\\+?|disney\\+?|paramount\\+?|on youtube|youtube|on imdb|imdb|letterboxd|justwatch|trakt|tmdb|the movie database|tv series|tv show";
const TAIL = new RegExp(`(?:^|[\\s,:;-]+)(?:${NOISE})[\\s!]*$`, "i"), SHARED = new RegExp("trailer|teaser|clip|imdb|youtube|letterboxd|justwatch|trakt|tmdb|season \\d|bande", "i");

/** "Severance | Season 2 Official Trailer | Apple TV+" → "Severance" */
export function clean(text) {
  const t = String(text).replace(/https?:\/\/\S+/g, " ").replace(/^\s*(check out\s+|(watch|regarde[rz]?)\s+(?=[“”"«]))/i, "").replace(/[“”"«»]/g, " ").replace(/\s+/g, " ").trim();
  const shared = SHARED.test(t);
  for (const part of t.split(/\s*[|•·⭐★]\s*|\s+[-–—]+\s+|\s*[([]|\s+:\s+/)) {
    let got = part.replace(/[)\]]/g, " ").replace(/#\S+/g, " ").replace(/\s+/g, " ").trim();
    for (let was = ""; shared && was !== got;) { was = got; got = got.replace(TAIL, ""); }
    got = got.replace(/^[\s,:;.'–—-]+|[\s,:;–—-]+$/g, "").trim();
    if (plain(got).length > 1) return got;
  }
  return "";
}
const yearIn = (text) => +(/[([](?:TV [^)]*?)?((?:19|20)\d\d)/.exec(text)?.[1] || 0);

/** What a link itself tells: {im} or {k, id, q, y}, {page: true} when only the page knows, or null. */
export function read(text) {
  const url = /https?:\/\/\S+/.exec(String(text))?.[0];
  if (!url) return null;
  let u; try { u = new URL(url.replace(/[)\].,]+$/, "")); } catch { return null; }
  const host = u.hostname.replace(/^(www|m|app|mobile)\./, ""), path = u.pathname.replace(/^\/[a-z]{2}(-[a-z]{2})?(?=\/)/i, "");
  let m;
  if (host.endsWith("imdb.com") && (m = /\/title\/(tt\d+)/.exec(u.pathname))) return { im: m[1] };
  if (host === "themoviedb.org" && (m = /\/(movie|tv)\/(\d+)(?:-([^/?]+))?/.exec(u.pathname))) return { k: m[1] === "tv" ? "show" : "movie", id: m[2], q: words(m[3] || ""), page: !m[3], url: u.href };
  const dated = (k, slug) => { const y = /-((?:19|20)\d\d)$/.exec(slug); return { k, q: words(y ? slug.slice(0, -5) : slug), y: y ? +y[1] : 0 }; };
  if (host === "trakt.tv" && (m = /\/(movies|shows)\/([^/?]+)/.exec(u.pathname))) return dated(m[1] === "shows" ? "show" : "movie", m[2]);
  if (host === "letterboxd.com" && (m = /\/film\/([^/?]+)/.exec(u.pathname))) return dated("movie", m[1]);
  if (host === "justwatch.com" && (m = /\/(movie|tv-show|tv-series|film|serie)\/([^/?]+)/.exec(path))) return dated(/^tv|^serie/.test(m[1]) ? "show" : "movie", m[2]);
  if (/(^|\.)(youtube\.com|youtu\.be|boxd\.it|netflix\.com|primevideo\.com|tv\.apple\.com|disneyplus\.com)$/.test(host)) return { page: true, url: u.href };
  return null;
}

/** {it}: this one. {q}: words to search for. PAGE(url): the name on that page, from the TV. */
export async function resolve(text, page) {
  const link = read(text) || {}, said = clean(text);
  if (link.im) {
    const both = await Promise.allSettled(["movie", "show"].map((k) => catalogue.details({ k, im: link.im, t: "" })));
    const got = both.map((x) => x.value).find((d) => d?.item?.t);
    if (got) return { it: got.item };
    return { q: said };
  }
  let q = link.q || said, y = link.y || yearIn(text);
  if (!q && link.page && page) { const name = await page(link.url).catch(() => ""); q = clean(name || ""); y = y || yearIn(name || ""); }
  if (!q) return { q: "" };
  try {
    const all = (await catalogue.search(q)).filter((x) => !link.k || x.k === link.k);
    const exact = all.filter((x) => plain(x.t) === plain(q));
    if (link.id) for (const x of (exact.length ? exact : all).slice(0, 5)) { const d = await catalogue.details(x).catch(() => null); if (String(d?.item?.id) === link.id) return { it: d.item }; }
    const right = y ? exact.filter((x) => Math.abs(x.y - y) <= 1) : exact;
    if (right.length === 1) return { it: right[0] };
  } catch { /* offline: the words are kept */ }
  return { q };
}
