import { keysFrom, unb64 } from "./seal.js";
import * as store from "./store.js";
import { Line } from "./line.js";
import * as catalogue from "./catalogue.js";
import * as news from "./news.js";
import * as matching from "./match.js";
import { cast as castRow } from "./people.js";
import { resolve, clean } from "./links.js";
import { h, icon, picture, tick, layer, closeAll, covered, back, sheet, choice, say, press, root, native, ios, android, installed, toggle as toggle_ } from "./ui.js";

const VERSION = "__VERSION__";
const REPO = "https://github.com/koubry02/Lune", APK = REPO + "/releases/latest/download/Lune.apk";
const $ = (id) => document.getElementById(id);

let line = null, tv = "off", play = {}, playAt = 0, lists = {}, mine = {}, seen = {}, recents = [], later = [], popular = null;
let here = "home", name = "", table = {};       // table: who sits at Match right now

// ---- titles --------------------------------------------------------------------
const key = (it) => `${it.k}:${it.id || it.im}`;
const same = (a, b) => a.k === b.k && ((a.id && a.id === b.id) || (a.im && a.im === b.im));
const loved = (it) => {
  const own = Object.values(mine).find((m) => same(m.it, it));
  return own ? own.on : (lists.hearts || []).some((x) => same(x, it));
};
const hearts = () => {
  const own = Object.values(mine).sort((a, b) => b.t - a.t);
  return [...own.filter((m) => m.on).map((m) => m.it), ...(lists.hearts || []).filter((x) => !own.some((m) => same(m.it, x)))];
};
const code = (it) => (it.s != null ? `S${it.s} E${it.e}` : "");
const day = (text) => {
  const d = new Date(String(text).slice(0, 10) + "T12:00:00"), away = Math.round((d - new Date().setHours(12, 0, 0, 0)) / 864e5);
  if (isNaN(d)) return "";
  return away === 0 ? "Today" : away === 1 ? "Tomorrow" : away === -1 ? "Yesterday" : away > 1 && away < 7 ? d.toLocaleDateString("en-GB", { weekday: "long" })
    : d.toLocaleDateString("en-GB", { day: "numeric", month: "short", ...(Math.abs(away) > 300 ? { year: "numeric" } : {}) });
};
const time = (s) => { s = Math.max(0, Math.floor(s)); const p = (n) => String(n).padStart(2, "0"); const m = Math.floor(s / 60); return m < 60 ? `${m}:${p(s % 60)}` : `${Math.floor(m / 60)}:${p(m % 60)}:${p(s % 60)}`; };

function setHeart(it, on, quiet) {
  const clean = Object.fromEntries(["k", "id", "im", "t", "y", "p", "w"].filter((f) => it[f]).map((f) => [f, it[f]]));
  for (const [k, m] of Object.entries(mine)) if (same(m.it, it)) delete mine[k];
  mine[key(it)] = { on, it: clean, t: Date.now() };
  store.put("mine", mine);
  line?.post({ c: "heart", on: on ? 1 : 0, ...clean, w: undefined, ...(quiet ? { m: 1 } : {}) });
  if (quiet) return refresh();
  tick("done");
  if (on && tv !== "on") say("Saved for the TV");
  if (on && it.k === "show") offerNews(it);
  refresh();
}
function heartButton(it, extra = "") {
  const b = h("button.heart" + extra, { "data-heart": "", onClick: (e) => { e.stopPropagation(); const on = !loved(it); setHeart(it, on); if (on) { b.classList.remove("pop"); b.offsetWidth; b.classList.add("pop"); } } }, icon("heart", 25));
  b.look = () => { const on = loved(it); b.classList.toggle("on", on); b.setAttribute("aria-label", (on ? "Remove from Watchlist: " : "Add to Watchlist: ") + it.t); b.setAttribute("aria-pressed", on); };
  b.look();
  return b;
}

// ---- what was watched: Trakt's, through the TV. seen: {key: {t, w: 0|1 or {season: [episodes]}}} ----
const marks = () => Array.isArray(lists.history);           // this TV knows how
const isSeen = (it, s, e) => { const w = seen[key(it)]?.w; return it.k === "movie" ? !!w : !!w?.[s]?.includes(e); };
const pending = (it) => (line?.mail || []).some((m) => m.what.c === "watched" && same(m.what, it));
function keepSeen(it, w) {
  seen[key(it)] = { t: Date.now(), w };
  const old = Object.keys(seen).sort((a, b) => seen[b].t - seen[a].t).slice(80);
  for (const k of old) delete seen[k];
  store.put("seen", seen);
}
async function askSeen(it) {
  if (!marks() || tv !== "on" || !it.id) return;
  const at = Date.now();
  try {
    const got = await line.ask({ c: "seen", k: it.k, id: it.id, im: it.im }, 15000);
    if (got.ok && !pending(it) && !((seen[key(it)]?.by || 0) > at - 8000)) keepSeen(it, got.seen);
  } catch { /* what we knew stays */ }
}
function setSeen(it, on, s, e) {
  const clean = Object.fromEntries(["k", "id", "im", "t", "y", "p"].filter((f) => it[f]).map((f) => [f, it[f]]));
  const that = it.k === "movie" ? {} : { s, e: e.e, et: e.t };
  let w = seen[key(it)]?.w;
  if (it.k === "movie") w = on ? 1 : 0;
  else { w = { ...w, [s]: (w?.[s] || []).filter((n) => n !== e.e) }; if (on) w[s].push(e.e); }
  keepSeen(it, w);
  seen[key(it)].by = Date.now();
  // The rows say it too, before the TV does.
  const other = (x) => !(same(x, it) && (it.k === "movie" || (x.s === s && x.e === e.e)));
  lists.history = [...(on ? [{ ...clean, ...that, w: it.k === "movie" ? it.w : e.p }] : []), ...lists.history.filter(other)];
  if (on && lists.watching) lists.watching = lists.watching.filter(other);
  store.put("lists", lists);
  line?.post({ c: "watched", on: on ? 1 : 0, ...clean, ...that, w: it.k === "movie" ? it.w : e.p });
  tick("done");
  if (tv !== "on") say("Saved for the TV");
  refresh();
}

// ---- telling the TV ---------------------------------------------------------------
async function ask(what, patience) {
  try {
    const got = await line.ask(what, patience);
    if (!got.ok) throw new Error("no");
    return got;
  } catch (e) {
    say(e.message === "off" ? "The TV is off" : e.message === "slow" ? "The TV didn't answer" : e.message === "no" ? "The TV couldn't do that" : "Lost the TV for a moment");
    return null;
  }
}
async function start(it, from) {
  const go = async () => {
    tick("done");
    say("Starting on the TV");
    await ask({ c: "watch", k: it.k, id: it.id, im: it.im, s: it.s, e: it.e, ...(from ? { start: 1 } : {}) }, 15000);
  };
  if (tv !== "on") return say(tv === "offline" ? "You're offline" : "The TV is off");
  if (!play.t) return go();
  const s = sheet(`Replace ${play.t}?`, "", h("div.acts", null,
    h("button.big", { onClick: () => { s.close(); go(); } }, icon("play", 20), h("span", null, "Play " + it.t)),
    h("button.big.second", { onClick: () => s.close() }, "Cancel")));
}
async function unwatch(it) {
  lists.watching = lists.watching.filter((x) => !same(x, it));
  refresh();
  tick("done");
  await ask({ c: "unwatch", k: it.k, id: it.id });
}
const control = (what) => { tick(); return ask(what); };

// ---- cards --------------------------------------------------------------------------
function poster(it, tag) {
  const pic = picture(it.p, it.t);
  const el = h("button.poster", { "aria-label": it.t }, !pic && h("span.name", null, it.t), pic, tag && h("span.tag", null, tag));
  if (pic) pic.addEventListener("error", () => el.append(h("span.name", null, it.t)));
  return press(el, () => openTitle(it, el), () => hold(it));
}
function wide(it, side) {
  const pic = h("span.pic", null, picture(it.w || it.p), it.pc ? h("span.done", null, h("i", { style: { width: it.pc + "%" } })) : null);
  return press(h("button.wide", { "aria-label": it.t }, pic, h("strong", null, it.t), h("small", null, h("i", null, it.s != null ? [code(it), it.et].filter(Boolean).join(" · ") : it.y || ""), side && h("em", null, side))),
    () => openTitle(it, pic), () => hold(it));
}
function hold(it) {
  const s = sheet(it.t, it.s != null ? [code(it), it.et].filter(Boolean).join(" · ") : it.y ? String(it.y) : "",
    (it.k === "movie" || it.s != null) && choice(it.pc ? "Resume" : "Play on the TV", "", () => { s.close(); start(it); }, { ico: "play" }),
    it.pc ? choice("Play from the beginning", "", () => { s.close(); start(it, true); }, { ico: "again" }) : null,
    choice(loved(it) ? "Remove from Watchlist" : "Add to Watchlist", "", () => { s.close(); setHeart(it, !loved(it)); }, { ico: "heart" }),
    marks() && it.id && (it.k === "movie" || it.s != null) && ((on) => choice(on ? "Mark as not watched" : "Mark as watched", "",
      () => { s.close(); setSeen(it, !on, it.s, { e: it.e, t: it.et, p: it.w }); }, { ico: "check" }))(isSeen(it, it.s, it.e) || (lists.history || []).some((x) => same(x, it) && x.s === it.s && x.e === it.e)),
    choice("Details", "", () => { s.close(); setTimeout(() => openTitle(it), 80); }, { ico: "info" }),
    tv === "on" && (lists.watching || []).some((x) => same(x, it)) && choice("Remove from Continue Watching", "", () => { s.close(); unwatch(it); }, { ico: "close" }));
}
const row = (title, items, card) => items?.length ? h("section.part", null, h("h2", null, title), h("div.row", null, items.map(card))) : null;
const ghosts = (n) => h("section.part", null, h("h2", null, "\u00a0"), h("div.row", null, Array.from({ length: n }, () => h("span.poster.ghost"))));
const empty = (ico, title, text, ...more) => h("div.empty", null, icon(ico, 44, 1.6), h("h2", null, title), text, ...more);

// ---- a screen whose title shrinks into its bar -----------------------------------------
function screen(id, title, right) {
  const body = h("div"), big = h("h1", null, title), bar = h("div.bar", null, h("b", null, title));
  const scroll = h("div.scroll", null, h("div.head", null, big, right), body);
  let last = 0;
  scroll.addEventListener("scroll", () => {
    const y = scroll.scrollTop, by = y - last;
    if (Math.abs(by) > 5 || y < 40) {           // the tabs make room on the way down, and are back on the way up
      if (y + scroll.clientHeight < scroll.scrollHeight - 4 || by > 0) tabs.classList.toggle("small", by > 0 && y > 60);
      last = y;
    }
    bar.style.setProperty("--shown", String(Math.min(1, Math.max(0, (y - 26) / 22))));
    if (y < 0) big.style.transform = `scale(${1 + Math.min(0.12, -y / 700)})`; else if (big.style.transform) big.style.transform = "";
  }, { passive: true });
  const el = h("main.screen.tab", { id, "aria-label": title }, h("div.tint"), scroll, bar);
  Object.assign(el, { body, scroll, parts: new Map() });
  return el;
}
/** Only what changed is drawn again, so rows keep their place. */
function fill(el, parts) {
  const next = new Map(), nodes = [];
  for (const [id, what, make] of parts) {
    const sign = JSON.stringify(what) ?? "", old = el.parts.get(id);
    const node = old && old.sign === sign ? old.node : make(what);
    if (!node) continue;
    if (old && old.node !== node) { const a = old.node.querySelector?.(".row"), b = node.querySelector?.(".row"); if (a && b) requestAnimationFrame(() => { b.scrollLeft = a.scrollLeft; }); }
    next.set(id, { sign, node });
    nodes.push(node);
  }
  el.parts = next;
  if (nodes.length !== el.body.childNodes.length || nodes.some((n, i) => el.body.childNodes[i] !== n)) el.body.replaceChildren(...nodes);
}

// ---- For You ------------------------------------------------------------------------------
function drawHome() {
  const some = ["watching", "week", "hearts", "series", "films"].some((n) => lists[n]?.length);
  fill(home, [
    ["update", native && ready(), (v) => v ? h("button.fresh", { onClick: update }, icon("get", 22), h("span", null, h("b", null, "Lune " + v + " is ready"), h("small", null, "Tap to update"))) : null],
    ["watching", lists.watching, (l) => row("Continue Watching", l, (it) => wide(it))],
    ["hearts", hearts().slice(0, 20), (l) => row("Watchlist", l, (it) => poster(it))],
    ["week", [lists.week, new Date().getDate()], ([l]) => row("This Week", l, (it) => wide(it, day(it.d)))],
    ["history", lists.history || [], (l) => row("Recently Watched", l, (it) => wide(it))],
    ["series", (lists.series?.length ? lists.series : popular?.show) || [], (l) => row("Trending series", l, (it) => poster(it))],
    ["films", (lists.films?.length ? lists.films : popular?.movie) || [], (l) => row("Trending movies", l, (it) => poster(it))],
    ["wait", !some && !popular, (w) => w && h("div", null, ghosts(4), ghosts(4))],
  ]);
}

// ---- Search -----------------------------------------------------------------------------------
let found = null, asked = "", looking = null, soon = 0;
function hit(it) {
  const facts = h("small", null, [it.k === "show" ? "Series" : "Movie", it.y].filter(Boolean).join(" · ")), score = h("small");
  const el = h("div.hit", null, h("button", { onClick: (e) => openTitle(it, e.currentTarget.querySelector(".poster")) },
    h("span.poster", null, picture(it.p)), h("span", null, h("b", null, it.t), facts, score)), heartButton(it));
  el.more = () => catalogue.details(it).then((d) => {
    if (!d) return;
    if (d.item.id) it.id = d.item.id;
    if (d.score) score.append("IMDb ", h("em", null, d.score));
    const seasons = new Set(d.episodes.map((e) => e.s)).size;
    if (seasons) facts.textContent += ` · ${seasons} season${seasons > 1 ? "s" : ""}`;
    else if (d.runtime) facts.textContent += ` · ${d.runtime}`;
  }).catch(() => {});
  return el;
}
function drawSearch() {
  const q = field.value.trim();
  if (!q) {
    return fill(find, [
      ["later", later, (l) => l.length ? h("section.part", null, h("h2", null, "To look up"), l.map((t) => words(t, "clock", () => { later = later.filter((x) => x !== t); store.put("later", later); }))) : null],
      ["recent", recents, (l) => l.length ? h("section.part", null, h("h2", null, "Recent"), l.slice(0, 5).map((t) => words(t, "search", () => { recents = recents.filter((x) => x !== t); store.put("recents", recents); }))) : null],
      ["series", (lists.series?.length ? lists.series : popular?.show) || [], (l) => row("Trending series", l, (it) => poster(it))],
      ["films", (lists.films?.length ? lists.films : popular?.movie) || [], (l) => row("Trending movies", l, (it) => poster(it))],
    ]);
  }
  fill(find, [
    ["hits", found?.items?.map(key), () => { const l = (found?.items || []).map(hit); l.slice(0, 7).forEach((x) => x.more()); return h("div", { style: { "padding-top": "10px" } }, l); }],
    ["none", found && !found.items.length ? q : 0, (t) => t && (found.failed
      ? empty("clock", "You're offline", "", h("div", { style: { "margin-top": "18px" } }, h("button.plain", { onClick: () => { later = [t, ...later.filter((x) => x !== t)].slice(0, 20); store.put("later", later); tick("done"); say("Kept under To look up"); setText(""); } }, "Look up “" + t + "” later")))
      : empty("search", "Nothing for “" + t + "”"))],
  ]);
}
const words = (t, ico, forget) => {
  const el = h("div.line-item", { style: { "padding-right": "8px" } }, h("button", { style: { display: "flex", gap: "14px", flex: 1, "min-width": 0, "align-items": "center", height: "50px" }, onClick: () => setText(t) }, h("i", { style: { opacity: 0.6 } }, icon(ico, 20)), h("span", null, t)),
    h("button", { "aria-label": "Remove " + t, style: { padding: "12px", opacity: 0.6 }, onClick: () => { forget(); drawSearch(); } }, icon("close", 18)));
  return el;
};
function setText(t) { field.value = t; typed(); }
function typed() {
  const q = field.value.trim();
  if (/https?:\/\/\S+\.\S/.test(q)) return look(q);
  clear.classList.toggle("off", !field.value); pasted.classList.toggle("off", !!field.value);
  clearTimeout(soon);
  if (q === asked) return drawSearch();
  asked = q;
  looking?.abort();
  if (!q) { found = null; return drawSearch(); }
  soon = setTimeout(async () => {
    looking = new AbortController();
    try { found = { items: await catalogue.search(q, looking.signal) }; } catch (e) { if (e.name === "AbortError") return; found = { items: [], failed: true }; }
    if (asked !== q) return;
    find.scroll.scrollTop = 0;
    drawSearch();
  }, 130);
}
function remember() {
  const q = field.value.trim();
  if (q.length < 2 || !found?.items.length) return;
  recents = [q, ...recents.filter((x) => x.toLowerCase() !== q.toLowerCase())].slice(0, 8);
  store.put("recents", recents);
}

// ---- Match: finding something together, or alone ---------------------------------------------------
let matchKind = ""; try { matchKind = localStorage.getItem("match") || ""; } catch { /* movies */ }
function openMatch(together) {
  if (tv !== "on") return say(tv === "offline" ? "You're offline" : "The TV is off");
  if (!table.who) return sheet("The TV needs the new Lune first", "Open What's new on the TV and install it.") && undefined;
  tick();
  matching.match({ ask: (what, patience) => line.ask(what, patience), start: (it) => start(it.k === "show" ? { ...it, s: 1, e: 1 } : it), heart: (it, on) => setHeart(it, on, true), switcher,
    kind: matchKind, kept: (k) => { matchKind = k; try { localStorage.setItem("match", k); } catch { /* next time movies */ } },
    together: together ?? !!table.who?.length, live: table, gone: refresh });
}
const matchButton = h("button.plain.call", { onClick: () => openMatch() });
function drawMatch() {
  const who = table.who || [];
  matchButton.replaceChildren(icon("cards", 21), who.length ? "Join " + who[0] : "Match");
  matchButton.classList.toggle("live", !!who.length);
}
function heardMatch(d) {
  const before = (table.who || []).length;
  table = d;
  drawMatch();
  if (matching.isOpen()) return matching.heard(d);
  if (d.who?.length && !before && !d.here && !document.hidden && !covered()) {
    const s = sheet(d.who[0] + " is looking for something to watch", "", h("div.acts", null,
      h("button.big", { onClick: () => { s.close(); setTimeout(() => openMatch(true), 60); } }, icon("cards", 21), "Join"), h("button.big.second", { onClick: () => s.close() }, "Not now")));
  }
}

// ---- Watchlist ------------------------------------------------------------------------------------
let kind = 0;
function drawList() {
  const all = hearts(), shown = all.filter((it) => !kind || it.k === (kind === 1 ? "show" : "movie"));
  const waiting = new Set((line?.mail || []).filter((m) => m.what.c === "heart" && m.what.on).map((m) => key(m.what)));
  fill(list, [
    ["switch", 0, () => switcher(["All", "Series", "Movies"], kind, (i) => { kind = i; drawList(); })],
    ["grid", [shown, [...waiting]], () => shown.length ? h("div.grid", null, shown.map((it) => poster(it, waiting.has(key(it)) ? "Waiting" : "")))
      : empty("heart", kind ? ["", "No series yet", "No movies yet"][kind] : "Nothing saved yet", "", h("div", { style: { "margin-top": "18px" } }, h("button.plain", { onClick: () => { show("find"); type(field); } }, icon("search", 19), "Search")))],
  ]);
}
function switcher(names, at, pick) {
  const thumb = h("i"), box = h("div.switch", { role: "group", style: { "--n": names.length, "--at": at } }, thumb);
  names.forEach((n, i) => box.append(h("button", { "aria-pressed": i === at, onClick: () => {
    box.style.setProperty("--at", i);
    [...box.querySelectorAll("button")].forEach((b, j) => b.setAttribute("aria-pressed", j === i));
    tick(); pick(i);
  } }, n)));
  box.set = (i) => { box.style.setProperty("--at", i); [...box.querySelectorAll("button")].forEach((b, j) => b.setAttribute("aria-pressed", j === i)); };
  return box;
}

// ---- Remote -------------------------------------------------------------------------------------------
const ui = {};
const newCast = (head) => castRow({ head, ask: (what, patience) => line.ask(what, patience), poster, swipeBack });
let view = 0, chosen = false, dragging = false;
const at = () => (play.t ? Math.min(play.of || 1e9, play.at + (play.on ? (performance.now() - playAt) / 1000 : 0)) : 0);
const tool = (ico, label, go) => h("button.tool", { onClick: go }, h("i", null, icon(ico, 24, 1.9)), label);
function buildRemote() {
  const rail = h("i"), bar = h("div.seek", { role: "slider", tabindex: 0, "aria-label": "Position" }, h("div.rail", null, rail));
  const left = h("span"), right = h("span");
  let want = 0;
  const move = (e) => { const r = bar.getBoundingClientRect(); want = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)); rail.style.transform = `scaleX(${want})`; left.textContent = time(want * play.of); };
  bar.addEventListener("pointerdown", (e) => { if (!play.of || play.live) return; dragging = true; bar.classList.add("held"); bar.setPointerCapture(e.pointerId); tick(); move(e); });
  bar.addEventListener("pointermove", (e) => dragging && move(e));
  for (const end of ["pointerup", "pointercancel"]) bar.addEventListener(end, (e) => {
    if (!dragging) return;
    dragging = false; bar.classList.remove("held");
    if (e.type === "pointerup") { jumpTo(want * play.of); control({ c: "seek", to: Math.round(want * play.of) }); }
  });
  bar.addEventListener("keydown", (e) => { const by = { ArrowLeft: -10, ArrowRight: 30 }[e.key]; if (by) step(by); });
  Object.assign(ui, { rail, bar, left, right, cover: h("div.cover"), title: h("h1"), sub: h("p"),
    pause: h("button.round.full", { onClick: toggle }), skip: h("button.plain.skip", { onClick: () => control({ c: "skip" }) }),
    subs: tool("subs", "Subtitles", () => tracks("sub")), aud: tool("sound", "Audio", () => tracks("aud")),
    next: tool("next", "Next", () => control({ c: "next" })), stop: tool("stop", "Stop", () => control({ c: "stop" })) });
  const about_ = () => play.id && openTitle({ k: play.k, id: String(play.id), im: play.im, t: play.t, p: play.p, w: play.w }, ui.cover);
  for (const el of [ui.cover, ui.title]) el.addEventListener("click", about_);
  const step = (by) => { jumpTo(at() + by); control({ c: "seek", by }); };
  ui.playing = h("div.playing", null, h("div.stage", null, ui.cover, ui.skip), h("div", null, ui.title, ui.sub, ui.bar, h("div.times", null, left, right)),
    h("div.control", null, h("button.round", { "aria-label": "Back 10 seconds", onClick: () => step(-10) }, h("b", null, "-10")), ui.pause, h("button.round", { "aria-label": "Forward 30 seconds", onClick: () => step(30) }, h("b", null, "+30"))),
    h("div.tools", null, ui.subs, ui.aud, ui.next, ui.stop));
  ui.who = newCast();
  ui.none = empty("tv", "Nothing is playing");
  const xbox = (k, sign) => pad(k, h("i", null, sign), h("span"));
  ui.arrows = h("div.arrows", null, wheel(), h("div.pads", null, xbox("b", "B"), xbox("x", "X"), xbox("y", "Y")),
    h("div.under", null, xbox("view", icon("view", 21, 1.9)), xbox("menu", icon("menu", 21, 2.1))));
  ui.switch = switcher(["Playing", "Remote"], 0, (i) => { view = i; chosen = true; drawRemote(); });
  remote.scroll.replaceChildren(ui.switch, ui.playing, ui.who, ui.none, ui.arrows);
  remote.querySelector(".bar").remove();
}
const key_ = (k) => { tick(); if (tv === "on") line.ask({ c: "key", k }).catch(() => {}); else say("The TV is off"); };
/** A button of the Xbox, with what it does on the TV right now. */
const pad = (k, ...inside) => h("button.pad", { "data-k": k, onClick: () => key_(k) }, ...inside);
const NAMES = { a: "Select", b: "Back", x: "More", y: "Search", view: "Home", menu: "Options" };
let does = null;
function drawPads() {
  for (const el of ui.arrows.querySelectorAll("[data-k]")) {
    const k = el.dataset.k === "ok" ? "a" : el.dataset.k, name = does && tv === "on" ? does[k] || "" : NAMES[k], to = el.querySelector("span");
    if (!to) continue;
    if (to.textContent !== name) to.textContent = name;
    el.classList.toggle("dim", !name);
    el.setAttribute("aria-label", (name || "Nothing") + ", " + k + " button");
  }
}
function wheel() {
  const el = h("div.wheel", null, ["up", "down", "left", "right"].map((k) => h("button", { "data-k": k, "aria-label": k }, icon(k, 32, 2.4))), h("button", { "data-k": "ok" }, h("span", null, "Select")));
  let timer, b;
  const stop = () => { clearInterval(timer); clearTimeout(timer); b?.classList.remove("held"); b = null; };
  el.addEventListener("pointerdown", (e) => {            // at the touch, not at the release
    b = e.target.closest("button"); if (!b) return;
    const k = b.dataset.k; e.preventDefault(); b.classList.add("held"); key_(k);
    if (k !== "ok") timer = setTimeout(() => { timer = setInterval(() => key_(k), 130); }, 380);
  });
  for (const end of ["pointerup", "pointercancel", "pointerleave"]) el.addEventListener(end, stop);
  el.addEventListener("click", (e) => { if (e.detail === 0) key_(e.target.closest("button")?.dataset.k); });     // keyboards and screen readers
  return el;
}
function toggle() { play.at = at(); playAt = performance.now(); play.on = play.on ? 0 : 1; drawPlay(); control({ c: play.on ? "play" : "pause" }); }
function jumpTo(s) { play.at = Math.min(play.of || 1e9, Math.max(0, s)); playAt = performance.now(); clock(); }
async function tracks(what) {
  const got = await ask({ c: "tracks" });
  if (!got) return;
  tick();
  const s = sheet(what === "sub" ? "Subtitles" : "Audio", got[what]?.length ? "" : "Nothing to choose from here.", (got[what] || []).map((t) => choice(t.n, t.l, () => { s.close(); control({ c: what, i: t.i }); }, { mark: t.on })));
}
function drawRemote() {
  if (!chosen) view = play.t ? 0 : 1;
  ui.switch.set(view);
  ui.playing.classList.toggle("off", !!view || !play.t);
  ui.none.classList.toggle("off", !!view || !!play.t);
  ui.arrows.classList.toggle("off", !view);
  ui.arrows.classList.toggle("asleep", tv !== "on");
  drawPads();
  // Only when the page is looked at: the TV is busy playing.
  const known_ = play.t && play.id && !play.live && !play.trailer && tv === "on";
  remote.scroll.classList.toggle("faces", !!known_);        // the room is there before the faces: nothing moves
  if (here === "remote") ui.who.show(known_ ? play : null);
  ui.who.classList.toggle("away_", !!view || !play.t);
  if (!play.t) return;
  const art = play.w || play.p || "";
  if (ui.cover.art !== art) { ui.cover.art = art; ui.cover.replaceChildren(picture(art) || ""); }
  ui.title.textContent = play.t;
  ui.sub.textContent = play.s != null ? [code(play), play.et].filter(Boolean).join(" · ") : play.live ? play.et || "" : "";
  ui.cover.classList.toggle("paused", !play.on);
  ui.pause.replaceChildren(icon(play.on ? "pause" : "play", 36)); ui.pause.setAttribute("aria-label", play.on ? "Pause" : "Play");
  ui.skip.textContent = play.skip || ""; ui.skip.classList.toggle("off", !play.skip);
  ui.next.classList.toggle("off", play.s == null);
  ui.bar.classList.toggle("off", !!play.live);
  clock();
}
function clock() {
  if (!play.t) return;
  const now = at(), far = play.of ? now / play.of : 0;
  if (!dragging) { ui.rail.style.transform = `scaleX(${far})`; ui.left.textContent = play.live ? "Live" : time(now); }
  ui.right.textContent = play.of && !play.live ? "Ends at " + new Date(Date.now() + (play.of - now) * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }) : "";
  mini.far.style.width = far * 100 + "%";
}

// ---- on the TV now, over the tabs -------------------------------------------------------------------------
const mini = h("div.now.away", { role: "button", tabindex: 0, "aria-label": "Open the remote", onClick: () => { chosen = false; show("remote"); } });
Object.assign(mini, { pic: h("div.pic"), t: h("strong"), sub: h("small"), far: h("i.far"), b: h("button.round.full", { onClick: (e) => { e.stopPropagation(); toggle(); } }) });
mini.append(mini.pic, h("span", null, mini.sub, mini.t), mini.b, mini.far);
function drawMini() {
  const up = !!play.t && here !== "remote";
  mini.classList.toggle("away", !up);
  root.classList.toggle("lifted", up);
  if (!play.t) return;
  const art = play.w || play.p || "";
  if (mini.art !== art) { mini.art = art; mini.pic.replaceChildren(picture(art) || ""); }
  mini.t.textContent = play.s != null ? `${play.t} · ${code(play)}` : play.t;
  mini.sub.textContent = play.on ? "On the TV now" : "Paused";
  mini.b.replaceChildren(icon(play.on ? "pause" : "play", 22)); mini.b.setAttribute("aria-label", play.on ? "Pause" : "Play");
}
function drawPlay() { drawMini(); drawRemote(); }

// ---- a title's page --------------------------------------------------------------------------------------------
function openTitle(it, from) {
  remember();
  document.activeElement?.blur?.();
  const hero = h("div.hero", null), about = h("div.about"), more = h("div"), who = newCast("Cast"), bar = h("div.bar", null, h("b", null, it.t));
  const scroll = h("div.scroll", null, hero, about, who, more);
  const el = h("main.screen.page", { "aria-label": it.t }, scroll, bar, h("button.back", { "aria-label": "Back", onClick: () => at_.close() }, icon("back", 24, 2.4)));
  scroll.addEventListener("scroll", () => {
    const y = scroll.scrollTop, img = hero.lastElementChild;
    bar.style.setProperty("--shown", String(Math.min(1, Math.max(0, (y - hero.offsetHeight + 120) / 50))));
    if (img) img.style.transform = y < 0 ? `translateY(${y}px) scale(${1 - y / hero.offsetHeight})` : `translateY(${y * 0.35}px)`;
  }, { passive: true });
  const art = (url) => { const p = picture(url); if (p) { p.loading = "eager"; hero.append(p); } };
  art(it.w && it.s == null ? it.w : it.p);
  root.append(el);

  // From the card into the page, and back into it.
  const under = document.querySelector(".tab.here");
  const box = from?.getBoundingClientRect(), all = root.getBoundingClientRect();
  const cut = box && box.width ? `inset(${box.top - all.top}px ${all.right - box.right}px ${all.bottom - box.bottom}px ${box.left - all.left}px round 14px)` : null;
  const full = "inset(0px 0px 0px 0px round 0px)", ease = "cubic-bezier(.32,.72,0,1)";
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (still) { /* just there */ } else if (cut) {
    el.animate([{ clipPath: cut }, { clipPath: full }], { duration: 420, easing: ease });
    under?.animate([{ transform: "none", filter: "brightness(1)" }, { transform: "scale(.95)", filter: "brightness(.5)" }], { duration: 420, easing: ease });
  } else el.animate([{ transform: "translateX(100%)" }, { transform: "none" }], { duration: 420, easing: ease });

  const at_ = layer((how) => {
    el.style.pointerEvents = "none";
    const gone = () => el.remove();
    if (how === "fast" || still) return gone();
    if (how === "swiped" || !cut || scroll.scrollTop > 200) {
      const x = el.x || 0;
      el.style.transform = "";
      under?.animate([{ transform: `translateX(${-28 * (1 - x)}%)`, filter: `brightness(${0.6 + 0.4 * x})` }, { transform: "none", filter: "brightness(1)" }], { duration: 300, easing: ease });
      if (under) { under.style.transform = under.style.filter = ""; }
      el.animate([{ transform: `translateX(${x * 100}%)` }, { transform: "translateX(100%)" }], { duration: 300, easing: ease, fill: "forwards" }).onfinish = gone;
    } else {
      under?.animate([{ transform: "scale(.95)", filter: "brightness(.5)" }, { transform: "none", filter: "brightness(1)" }], { duration: 340, easing: ease });
      el.animate([{ clipPath: full, opacity: 1 }, { opacity: 1, offset: 0.7 }, { clipPath: cut, opacity: 0 }], { duration: 340, easing: ease, fill: "forwards" }).onfinish = gone;
    }
  });
  swipeBack(el, under, () => at_.close("swiped"));

  // What it says: at once what we know, the rest when it is there.
  const heart = heartButton(it);
  const button = h("button.big"), second = h("button.plain.off", null, "From the beginning"), trailer = h("a.plain.off", { target: "_blank", rel: "noopener" }, icon("film", 20), "Trailer");
  const done = h("button.plain.off", { onClick: () => { setSeen(it, !isSeen(it)); ticks(); } }, icon("check", 20, 2.6), h("span"));
  let eps = [], ticks = () => {
    done.classList.toggle("off", !(it.k === "movie" && marks() && it.id && out));
    done.lastChild.textContent = isSeen(it) ? "Watched" : "Mark as watched";
    done.setAttribute("aria-pressed", isSeen(it));
    for (const b of more.querySelectorAll(".seen")) b.setAttribute("aria-pressed", isSeen(it, +b.dataset.s, +b.dataset.e));
  }, out = false;
  const facts = h("div.facts"), text = h("p.short", { onClick: () => text.classList.toggle("short") });
  about.append(h("h1", null, it.t), facts, text, h("div.acts", null, button, heart), h("div.more", null, second, done, trailer));
  const act = (label, what, off) => { button.replaceChildren(...(off ? [] : [icon("play", 20)]), label); button.disabled = !!off; button.onclick = () => what && start(what); };
  const known = (lists.watching || []).find((x) => same(x, it));
  const went = (x) => { second.classList.remove("off"); second.onclick = () => start(x, true); };
  const lead = () => {
    const x = it.s != null ? it : known;
    if (it.k === "movie") { act(known?.pc ? "Resume" : "Play on the TV", it); if (known?.pc) went(it); }
    else if (x) { act(`${x.pc ? "Resume" : "Play"} ${code(x)}`, { ...it, ...x, im: it.im || x.im }); if (x.pc) went({ ...it, ...x }); }
    else {                                     // where it goes on, or the beginning
      const last = eps.reduce((n, e, i) => (isSeen(it, e.s, e.e) ? i : n), -1), next = eps[last + 1] || eps[0] || { s: 1, e: 1 };
      if (eps.length && !next.out) act("Comes out " + day(next.d), null, true);
      else act(`Play S${next.s} E${next.e}`, { ...it, s: next.s, e: next.e, et: next.t });
    }
  };
  const sayFacts = (d) => {
    const seasons = d ? new Set(d.episodes.map((e) => e.s)).size : 0;
    facts.replaceChildren(...[it.y && String(it.y), seasons ? `${seasons} season${seasons > 1 ? "s" : ""}` : it.k === "movie" && d?.runtime, ...(d?.genres?.slice(0, 2) || [])].filter(Boolean).map((t) => h("span", null, t)),
      ...(d?.score ? [h("span", null, "IMDb ", h("em", null, d.score))] : []));
  };
  lead(); sayFacts(null); ticks();
  const whoIsIn = () => tv === "on" && it.id && who.show(it.s != null ? it : { k: it.k, id: it.id, t: it.t });
  whoIsIn();
  const knows = () => askSeen(it).then(() => { if (el.isConnected) { ticks(); if (it.k === "show" && eps.some((e) => e.out)) lead(); } });
  catalogue.details({ ...it, s: undefined, e: undefined, et: undefined }).then((d) => {
    if (!d || !el.isConnected) return;
    if (!it.id && d.item.id) it.id = d.item.id;
    if (!it.im) it.im = d.item.im;
    if (!it.y) it.y = d.item.y;
    heart.look(); whoIsIn();
    if (d.item.w && !(it.w && it.s == null)) art(d.item.w);
    sayFacts(d);
    text.textContent = d.text;
    if (/^[\w-]{11}$/.test(d.trailer)) { trailer.href = "https://www.youtube.com/watch?v=" + d.trailer; trailer.classList.remove("off"); }
    if (it.k === "movie") { out = !!d.out; if (!out) act(d.date ? "Comes out " + day(d.date) : "Not out yet", null, true); ticks(); knows(); return; }
    eps = d.episodes;
    if (eps.some((e) => e.out)) lead();
    knows();
    if (d.episodes.length && !d.episodes.some((e) => e.out)) act("Starts " + day(d.episodes[0].d), null, true);
    episodes(d.episodes, it.s ?? known?.s);
  }).catch(() => { if (!text.textContent) text.textContent = navigator.onLine ? "" : "You're offline"; });

  function episodes(eps, first) {
    if (!eps.length) return;
    const seasons = [...new Set(eps.map((e) => e.s))];
    const box2 = h("div"), chips = h("div.chips", null, seasons.map((n) => h("button", { "data-s": n, onClick: () => { tick(); pick(n, true); } }, "Season " + n)));
    const pick = (n, tapped) => {
      for (const c of chips.children) { const on = +c.dataset.s === n; c.setAttribute("aria-pressed", on); if (on) requestAnimationFrame(() => { chips.scrollLeft = c.offsetLeft - (chips.clientWidth - c.offsetWidth) / 2; }); }
      box2.replaceChildren(...eps.filter((e) => e.s === n).map((e) => h("div.epline", null, h("button.ep" + (e.out ? "" : ".later"), { onClick: () => (e.out ? start({ ...it, s: e.s, e: e.e, et: e.t }) : say(e.d ? "Comes out " + day(e.d) : "Not out yet")) },
        h("span.pic", null, picture(e.p)), h("span", null, h("strong", null, `${e.e}. ${e.t || "Episode " + e.e}`), h("small", null, day(e.d)))),
        e.out && marks() && it.id && h("button.seen", { "data-s": e.s, "data-e": e.e, "aria-label": "Watched: episode " + e.e, "aria-pressed": isSeen(it, e.s, e.e), onClick: (x) => { setSeen(it, !isSeen(it, e.s, e.e), e.s, e); ticks(); if (isSeen(it, e.s, e.e)) { x.currentTarget.classList.remove("pop"); x.currentTarget.offsetWidth; x.currentTarget.classList.add("pop"); } } }, icon("check", 19, 2.8)))));
      if (tapped) { const y = chips.offsetTop - scroll.clientHeight * 0.12; if (scroll.scrollTop > y) scroll.scrollTo({ top: more.offsetTop - 90 }); }
    };
    more.replaceChildren(chips, box2);
    pick(seasons.includes(first) ? first : seasons.find((n) => eps.some((e) => e.s === n && e.out)) ?? seasons[0]);
  }
}

/** From the left edge, the page follows the finger and the one below shows. */
function swipeBack(el, under, done) {
  let x0 = null, y0 = 0, on = false, x = 0, last = 0, t = 0, v = 0;
  el.addEventListener("touchstart", (e) => { const p = e.touches[0]; x0 = p.clientX < 30 && e.touches.length === 1 ? p.clientX : null; y0 = p.clientY; on = false; last = p.clientX; t = e.timeStamp; }, { passive: true });
  el.addEventListener("touchmove", (e) => {
    if (x0 == null) return;
    const p = e.touches[0];
    if (!on) { if (Math.abs(p.clientY - y0) > 12) { x0 = null; return; } if (p.clientX - x0 < 6) return; on = true; }
    if (e.cancelable) e.preventDefault();
    v = (p.clientX - last) / Math.max(1, e.timeStamp - t); last = p.clientX; t = e.timeStamp;
    x = Math.min(1, Math.max(0, (p.clientX - x0) / el.clientWidth));
    el.style.transform = `translateX(${x * 100}%)`;
    if (under) { under.style.transform = `translateX(${-28 * (1 - x)}%)`; under.style.filter = `brightness(${0.6 + 0.4 * x})`; }
  }, { passive: false });
  const end = () => {
    if (!on) return;
    on = false; x0 = null; el.x = x;
    if (x > 0.38 || v > 0.45) return done();
    const ease = "cubic-bezier(.32,.72,0,1)";
    el.animate([{ transform: `translateX(${x * 100}%)` }, { transform: "none" }], { duration: 260, easing: ease });
    el.style.transform = "";
    if (under) under.style.transform = under.style.filter = "";
  };
  el.addEventListener("touchend", end); el.addEventListener("touchcancel", end);
}

// ---- tabs -----------------------------------------------------------------------------------------------------------
const home = screen("home", "For You", h("button.gear", { "aria-label": "Settings", onClick: settings }, icon("gear", 25))), find = screen("find", "Search"), list = screen("list", "Watchlist", matchButton), remote = screen("remote", "Remote");
const away = h("p.away-line");              // says something only when the TV is not there
home.scroll.querySelector(".head").after(away);
const screens = { home, find, list, remote };
const field = h("input", { id: "q", type: "search", placeholder: "Movies and series", autocomplete: "off", autocorrect: "off", autocapitalize: "off", spellcheck: "false", enterkeyhint: "search", "aria-label": "Search movies and series" });
const clear = h("button.off", { "aria-label": "Clear", style: { padding: "11px" }, onPointerdown: (e) => e.preventDefault(), onClick: () => { setText(""); if (document.activeElement !== field) type(field); } }, icon("close", 20));
const pasted = h("button.paste", { "aria-label": "Paste a title or a link", onClick: paste }, "Paste");
const tabs = h("nav.tabs", { role: "tablist", "aria-label": "Main" }, [["home", "home", "For You"], ["find", "search", "Search"], ["list", "heart", "Watchlist"], ["remote", "remote", "Remote"]].map(([id, ico, label]) =>
  h("button", { role: "tab", id: "to-" + id, "aria-label": label, "aria-selected": false, onClick: () => { if (here === id) { if (id === "find" && !find.scroll.scrollTop) type(field); screens[id].scroll.scrollTo({ top: 0, behavior: "smooth" }); } show(id, true); } }, icon(ico, 27, 1.9))));
tabs.prepend(h("i.patch"));
/** A finger that slides along the bar takes the patch with it; the tab it is on when it lets go opens. */
{
  const ids = ["home", "find", "list", "remote"];
  let from = null, over = -1;
  const place = (x) => { const r = tabs.getBoundingClientRect(), one = (r.width - 10) / 4; return Math.min(3, Math.max(0, (x - r.left - 5) / one - 0.5)); };
  tabs.addEventListener("pointerdown", (e) => { from = e.clientX; over = -1; });
  tabs.addEventListener("pointermove", (e) => {
    if (from == null || (over < 0 && Math.abs(e.clientX - from) < 8)) return;
    if (over < 0) { tabs.setPointerCapture(e.pointerId); tabs.classList.add("held"); }
    const at = place(e.clientX), now = Math.round(at);
    tabs.style.setProperty("--at", at);
    if (now !== over) { if (over >= 0) tick(); over = now; tabs.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-selected", i === now)); }
  });
  const up = (e) => {
    if (from != null && over >= 0) {
      tabs.classList.remove("held");
      tabs.addEventListener("click", (c) => { c.stopPropagation(); c.preventDefault(); }, { capture: true, once: true });
      setTimeout(() => tabs.dispatchEvent(new Event("click")), 50);           // when no click came, forget about it
      show(e.type === "pointerup" ? ids[over] : here);
    }
    from = null; over = -1;
  };
  tabs.addEventListener("pointerup", up); tabs.addEventListener("pointercancel", up);
}

function show(id, tapped) {
  if (covered()) closeAll();
  if (tapped && here !== id) tick();
  if (id === "remote" && here !== "remote") chosen = false;
  here = id;
  tabs.classList.remove("small");
  tabs.style.setProperty("--at", Object.keys(screens).indexOf(id));
  for (const [n, el] of Object.entries(screens)) { el.classList.toggle("here", n === id); el.inert = n !== id; $("to-" + n).setAttribute("aria-selected", n === id); }
  if (id !== "find") field.blur();
  drawPlay();
  store.put("tab", id);
}

let drawing = 0;
function refresh() {
  if (drawing) return;
  drawing = requestAnimationFrame(() => {
    drawing = 0;
    drawHome(); drawList(); drawSearch(); drawPlay();
    document.querySelectorAll("[data-heart]").forEach((b) => b.look());
    away.textContent = tv === "off" ? "TV is off" : tv === "offline" ? "You're offline" : "";
  });
}

function settings() {
  const s = sheet("Settings", "", h("div.lines", null,
      choice("Name", "", () => { s.close(); ios ? askName() : setTimeout(askName, 60); }, { ico: "person", value: name || "Add" }),
      news.can() && installed && toggle_("New episode notifications", newsOn, turnNews, "bell"),
      android && !native && choice("Get the Android app", "", () => { location.href = APK; }, { ico: "add" })),
    h("div.lines", null, choice("About", "", () => { s.close(); setTimeout(about, 60); }, { ico: "info", value: ready() ? "Update ready" : VERSION })),
    h("div.lines", null, choice("Unlink this phone", "", () => { s.close(); setTimeout(unlink, 60); }, { ico: "trash", danger: true })));
}
const site = (label, ico, href) => h("a.line-item", { href, target: "_blank", rel: "noopener" }, icon(ico, 23), h("span", null, label), icon("out", 18));
/** The version that waits, also when somebody chose Later. */
let newerApp = false;           // the web app: taken in, shows at the next quiet moment
const higher = (a, b) => { const [x, y] = [a, b].map((v) => String(v).split(".").map(Number)); return (x[0] - y[0] || (x[1] || 0) - (y[1] || 0)) > 0; };
let found_ = "";                              // a newer version of the Android app, from this start
const kept_ = (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } };
function ready() {
  if (!native) return newerApp ? "new" : "";
  const v = found_ || kept_("found") || kept_("later").split(" ")[0];
  return v && higher(v, VERSION) ? v : "";
}
let checked = null;             // the Android app answers here
function keepFound(v) { found_ = v; try { localStorage.setItem("found", v); } catch { /* found again next time */ } drawUpdate(); refresh(); }
const update = () => { say("Downloading"); native.update(); };
/** It stays on For You and at the gear until it is installed. */
function drawUpdate() { home.querySelector(".gear")?.classList.toggle("dot", !!(native && ready())); }
async function check() {
  if (native) {
    if (!native.check) return ready();
    const v = await new Promise((done) => { checked = done; setTimeout(() => done(null), 20000); native.check(); });
    checked = null;
    if (v) keepFound(v);
    return v;
  }
  const reg = await navigator.serviceWorker?.getRegistration();
  if (!reg) return "";
  await reg.update();
  if (!newerApp && (reg.installing || reg.waiting)) await new Promise((done) => { navigator.serviceWorker.addEventListener("controllerchange", () => setTimeout(done), { once: true }); setTimeout(done, 20000); });
  return ready();
}
function updateRow() {
  const row = h("div");
  const draw = (label, value, go, ico = "again") => row.replaceChildren(choice(label, "", go || (() => {}), { ico, value }));
  const offer = (v) => draw(v === "new" ? "Update now" : "Update to " + v, "", () => { if (!native) return location.reload(); update(); }, "get");
  const ask = async () => {
    draw("Checking", "");
    try { const v = await check(); v ? offer(v) : v == null ? draw("You're offline. Try again", "", ask) : draw("Lune is up to date", "", ask, "check"); }
    catch { draw("You're offline. Try again", "", ask); }
  };
  ready() ? offer(ready()) : draw("Check for update", "", ask);
  return row;
}
const about = () => sheet("", "",
  h("div.credits", null, h("img", { src: "icons/icon-192.png", alt: "" }), h("h2", null, "Lune"), h("small", null, "Version " + VERSION),
    h("p", null, "A Kodi build for Xbox and the app for your phone. Made at home, with a lot of help from AI.")),
  h("div.lines", null, updateRow()),
  h("div.lines", null, site("Lune on GitHub", "code", REPO), site("Report a problem", "flag", REPO + "/issues")));

// ---- notifications ----
let voice = "", newsOn = false;
async function turnNews(on) {
  if (!on) { await news.stop(line); newsOn = false; say("Notifications are off"); return false; }
  if (tv === "offline") { say("You're offline"); return false; }
  const why = await news.start(line, voice).catch(() => "failed");
  if (native) return;                       // Android asks now, and tells us: lune.newsState()
  if (why) say(why === "refused" ? (ios ? "Allow them: Settings, Notifications, Lune" : "Allow notifications for Lune in the phone's settings") : why === "offline" ? "You're offline" : "That didn't work. Try again later");
  return (newsOn = await news.on());
}
/** Once: right after the first link, or after the first series somebody saves. */
async function offerNews() {
  if (!news.can() || news.refused() || newsOn || (await store.get("offered")) || !installed) return;
  store.put("offered", true);
  setTimeout(() => {
    if (covered()) return store.put("offered", false);
    const s = sheet("Know when a new episode is out", "Lune tells you when a series you follow has a new episode, also when the TV is off. It sends nothing else.", h("div.acts", null,
      h("button.big", { onClick: () => { s.close(); turnNews(true); } }, "Allow notifications"), h("button.big.second", { onClick: () => s.close() }, "Not now")));
  }, 900);
}
/** A tapped notification: its series. */
async function opened() {
  const what = await store.get("open");
  if (!what) return;
  await store.put("open", null);
  if (Date.now() - what.t < 60e3) { closeAll(); setTimeout(() => openTitle({ ...what.it, s: undefined, e: undefined, et: undefined }), 60); }
}

/** The box is ready to type in once its sheet has arrived. */
const typeSoon = (input) => {
  if (!ios) return void setTimeout(() => input.isConnected && input.focus({ preventScroll: true }), 420);
  easyTap(input);
  // The keyboard of an iPhone only comes with a tap, and only at once. Without
  // one the box would look ready and stay deaf: leave it for the finger.
  if (navigator.userActivation?.isActive) type(input);
};
function askName(then) {
  const input = h("input", { value: name, placeholder: "Name", maxlength: 24, autocomplete: "given-name", enterkeyhint: "done", "aria-label": "Your name" });
  const save = () => { const t = input.value.trim(); if (t) { name = t; line.name = t; store.put("name", t); line.ask({ c: "name", t }).catch(() => {}); } input.blur(); s.close(); if (typeof then === "function") then(); };
  const s = sheet("What's your name?", "", h("div.field", null, input), h("div.acts", null, h("button.big", { onClick: save }, "Done")));
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });       // never onkeydown = e => x && y: a false there stops the letter
  typeSoon(input);
}
function unlink() {
  const s = sheet("Unlink this phone?", "Linking it again takes a new code from the TV.", h("div.acts", null,
    h("button.big.danger", { onClick: async () => { s.close(); try { await line.ask({ c: "bye" }, 1500); } catch { /* the TV hears it next time */ } forget(); } }, "Unlink"),
    h("button.big.second", { onClick: () => s.close() }, "Cancel")));
}
async function forget() {
  await news.stop(line).catch(() => {});
  native?.unlinked?.();
  await store.clear();
  location.reload();
}

// Typing on the TV: when its keyboard is open, the phone offers its own.
let typing = null;
function keyboard(open) {
  if (!open) { typing?.close(); typing = null; return; }
  if (typing || here !== "remote") return;
  const input = h("input", { placeholder: "Type here", autocomplete: "off", autocapitalize: "off", enterkeyhint: "done", "aria-label": "Text for the TV" });
  const send = (done) => line.ask({ c: "text", t: input.value, done }).catch(() => {});
  input.oninput = () => send(false);
  input.onkeydown = (e) => { if (e.key === "Enter") { send(true); typing?.close(); typing = null; } };
  typing = sheet("Type on the TV", "", h("div.field", null, input), h("div.acts", null, h("button.big", { onClick: () => { send(true); typing?.close(); typing = null; } }, "Done")));
  typeSoon(input);
}

// ---- the line -------------------------------------------------------------------------------------------------------------
function join(link) {
  line = new Line(link, name || (native?.model?.() || (ios ? "iPhone" : android ? "Android" : "Computer")));
  line.addEventListener("state", (e) => { tv = e.detail; if (tv === "on" && matching.isOpen()) matching.heard({ back: 1 }); if (tv === "off") { table = {}; drawMatch(); } if (tv === "off" || tv === "offline") { play = {}; keyboard(0); } refresh(); });
  line.addEventListener("mail", refresh);
  line.addEventListener("open", () => {
    if (native?.news) line.plain({ ask: "news" });
    else if (news.can()) { line.plain({ ask: "voice" }); news.again(line).catch(() => {}); }
  });
  line.addEventListener("voice", (e) => { voice = e.detail; });
  line.addEventListener("news", (e) => native?.news?.(JSON.stringify(e.detail)));
  line.addEventListener("push", (e) => { if (e.detail !== 0 && e.detail !== 201) say("Notifications didn't arrive. Try again later"); });
  line.addEventListener("unpaired", async () => { await store.clear(); native?.unlinked?.(); sessionStorage.setItem("why", "gone"); location.reload(); });
  line.addEventListener("heard", ({ detail: d }) => {
    if (d.lists) {
      lists = d.lists;
      store.put("lists", lists);
      const when = d.kept || Date.now();
      for (const [k, m] of Object.entries(mine)) {       // ours until the TV says the same, or long enough
        const there = lists.hearts?.some((x) => same(x, m.it));
        if (!!there === m.on || (!d.kept && when - m.t > 10 * 60e3 && !line.mail.length)) delete mine[k];
      }
      store.put("mine", mine);
    }
    if (d.play) { play = d.play; playAt = performance.now(); native?.playing?.(JSON.stringify(play)); }
    if (d.bar) does = d.bar;
    if (d.match) heardMatch(d.match);
    if ("kb" in d) keyboard(d.kb);
    refresh();
  });
  line.start();
}

export const parse = (text) => {
  const m = /^(https?:\/\/[^/#?]+)\/#p=([\w-]{22})\.([\w-]{6})\.([\w-]{43})$/.exec(String(text).trim());
  if (!m) return null;
  if (!native && m[1] !== location.origin) return null;     // only the TV we belong to
  return { host: m[1], room: m[2], phone: m[3], raw: unb64(m[4]), hash: `${m[2]}.${m[3]}.${m[4]}` };
};
async function pair(link) {
  const keys = await keysFrom(link.raw), full = { host: link.host, room: link.room, phone: link.phone, keys };
  const good = await new Promise((done) => {
    const trial = new Line(full, name || (native?.model?.() || (ios ? "iPhone" : android ? "Android" : "Computer")));
    const end = setTimeout(() => finish(false), 15000);
    const finish = (ok) => { clearTimeout(end); trial.done = trial.over = true; trial.drop(); done(ok); };
    trial.addEventListener("state", (e) => e.detail === "on" && finish(true));
    // The TV may still be telling the relay about this phone: try for a while.
    trial.addEventListener("unpaired", () => setTimeout(() => { if (trial.done) return; trial.over = false; trial.connect(); }, 700));
    trial.connect();
  });
  if (!good) return false;
  await store.put("link", full);
  navigator.storage?.persist?.().catch(() => {});
  native?.linked?.(JSON.stringify({ host: link.host, room: link.room, phone: link.phone, key: link.raw.reduce((s, b) => s + b.toString(16).padStart(2, "0"), "") }));
  link.raw.fill(0);
  return true;
}

// ---- before a phone is linked ---------------------------------------------------------------------------------------------
async function scan() {
  const video = h("video", { playsinline: true, muted: true, autoplay: true });
  const box = h("div.camera", null, video, h("div.window"), h("p", null, "Point it at the code on the TV"), h("button.back", { "aria-label": "Close", onClick: () => at_.close() }, icon("close", 22, 2.4)));
  let stream, over = false;
  const at_ = layer(() => { over = true; stream?.getTracks().forEach((t) => t.stop()); box.remove(); });
  root.append(box);
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: "environment", width: { ideal: 1280 } } }); }
  catch { at_.close(); say(ios ? "Allow the camera: Settings, Apps, Safari, Camera" : "Allow the camera to scan the code"); return null; }
  if (over) { stream.getTracks().forEach((t) => t.stop()); return null; }
  video.onplaying = () => video.classList.add("in");         // black until there is a picture
  video.srcObject = stream;
  await video.play().catch(() => {});
  const read = await reader();
  const cv = document.createElement("canvas"), c = cv.getContext("2d", { willReadFrequently: true });
  while (!over) {
    await new Promise((r) => setTimeout(r, 90));
    const w = video.videoWidth, hh = video.videoHeight;
    if (!w) continue;
    const side = Math.min(w, hh), size = Math.min(640, side);
    cv.width = cv.height = size;
    c.drawImage(video, (w - side) / 2, (hh - side) / 2, side, side, 0, 0, size, size);
    const link = parse(await read(cv, c));
    if (link) { tick("done"); at_.close(); return link; }
  }
  return null;
}
async function reader() {
  if ("BarcodeDetector" in window) {
    try { const d = new BarcodeDetector({ formats: ["qr_code"] }); return async (cv) => (await d.detect(cv).catch(() => []))[0]?.rawValue || ""; } catch { /* the other way */ }
  }
  const { default: jsQR } = await import("../lib/jsqr.js");
  return async (cv, c) => { const d = c.getImageData(0, 0, cv.width, cv.height); return jsQR(d.data, d.width, d.height, { inversionAttempts: "dontInvert" })?.data || ""; };
}

let install = null;
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); install = e; });
const step = (n, ...what) => h("li", null, h("i", null, typeof n === "string" ? icon(n, 21) : String(n)), h("span", null, ...what));

function welcome(link) {
  const icon_ = h("img.icon", { src: "icons/icon-192.png", alt: "" });
  const page = h("main.screen.start"), put = (...x) => page.replaceChildren(icon_, ...x.filter(Boolean),
    h("div.below", null, h("button.quiet", { onClick: async () => (await import("./setup.js")).setup(async () => { const l = await scan(); if (l) linking(l); }) }, "Put Lune on the Xbox"), h("button.quiet", { onClick: about }, "About")));
  root.replaceChildren(page);
  const linking = async (l) => {
    page.replaceChildren(icon_, h("h1", null, "Joining your TV"), h("div.wait"));
    if (await pair(l)) { sessionStorage.setItem("new", "1"); return location.replace(location.pathname); }
    ask1("That code has expired. The TV has a new one under Options, Phones.");
  };
  const ask1 = (why) => put(h("h1", null, "Link your TV"), why && h("p", null, why),
    h("ol.steps", null, step("tv", "On the TV: Options, Phones"), step("add", "Choose Add a phone"), step("scan", "Scan the code it shows")),
    h("div.foot", null, h("button.big", { onClick: async () => { const l = await scan(); if (l) linking(l); } }, icon("scan", 22), "Scan")));
  if (ios && !installed) {
    return put(h("h1", null, "Put Lune on your iPhone"), 
      h("ol.steps", null, step("share", "Tap Share. On newer iPhones, tap ··· first"), step("add", "Choose Add to Home Screen, then Add"), step("scan", "Open Lune from there and scan the code on the TV")));
  }
  if (link && android && !installed) {
    const { hash } = link;
    return put(h("h1", null, "Link your TV"), h("ol.steps"), h("div.foot", null,
      h("a.big", { href: `intent://link/${hash}#Intent;scheme=lune;package=com.koubry.lune;S.browser_fallback_url=${encodeURIComponent(APK)};end` }, "Open in the app"),
      h("button.big.second", { onClick: () => linking(link) }, "Use it here")));
  }
  if (link) return linking(link);
  if (android && !installed) {
    return put(h("h1", null, "Put Lune on your phone"), h("ol.steps"),
      h("div.foot", null, h("a.big", { href: APK }, "Get the Android app"),
        h("button.big.second", { onClick: async () => { if (install) { install.prompt(); await install.userChoice.catch(() => {}); } ask1(); } }, install ? "Install from the browser" : "Use it here")));
  }
  ask1(sessionStorage.getItem("why") === "gone" ? "This phone was unlinked on the TV." : "");
  sessionStorage.removeItem("why");
}

// ---- start ---------------------------------------------------------------------------------------------------------------------
/** Start typing in BOX. An iPhone pushes the whole page up to show a box that it
 *  finds low on the screen, and iOS 26 does not always put it back (WebKit bug
 *  297779). So for that one moment the box is somewhere at the top, and we make the
 *  room for the keyboard ourselves, at the height it had the last time. */
let keys_ = 0; try { keys_ = +localStorage.getItem("keys") || 0; } catch { /* learns it again */ }
function type(box) {
  if (!ios) return box.focus({ preventScroll: true });
  box.style.transform = "translateY(-2000px)";
  box.focus({ preventScroll: true });
  requestAnimationFrame(() => { box.style.transform = ""; });
  if (keys_ && installed) { root.style.setProperty("--kb", keys_ + "px"); if (box === field) root.classList.add("typing"); }
}
/** The same for a tap on the box itself, or on what is around it (AREA). */
function easyTap(box, area = box) {
  let from = null;
  area.addEventListener("touchstart", (e) => { from = e.touches[0]; }, { passive: true });
  area.addEventListener("touchend", (e) => {
    const to = e.changedTouches[0], away = !from || Math.hypot(to.clientX - from.clientX, to.clientY - from.clientY) > 12;
    if (away || e.target.closest("button")) return;
    if (document.activeElement === box) {
      if (innerHeight - (window.visualViewport?.height || innerHeight) > 120) return;       // typing: the finger moves the cursor
      box.blur();                                             // it has the cursor but no keyboard
    }
    e.preventDefault();
    type(box);
  });
}
function keyboardRoom() {
  if (native) return;                     // the Android app says it itself: lune.room()
  const vv = window.visualViewport;
  let wait;
  const look = () => {
    const kb = Math.max(0, innerHeight - vv.height), open = kb > 120, box = document.activeElement?.matches?.("input") && document.activeElement;
    clearTimeout(wait);
    if (!open && box && ios) return void (wait = setTimeout(() => { if (innerHeight - vv.height <= 120) { root.style.setProperty("--kb", "0px"); root.classList.remove("typing"); } }, 900));      // on its way, or a real keyboard
    if (open && ios && installed && Math.abs(kb - keys_) > 1) { clearTimeout(look.keep); look.keep = setTimeout(() => { if (Math.abs(innerHeight - vv.height - kb) < 1) { keys_ = kb; try { localStorage.setItem("keys", kb); } catch { /* fine */ } } }, 500); }
    // An iPhone pushes the page up under the keyboard: go along with it, so nothing moves.
    root.style.transform = open && vv.offsetTop > 0 ? `translateY(${vv.offsetTop}px)` : "";
    root.style.setProperty("--kb", open ? kb + "px" : "0px");
    root.classList.toggle("typing", open && document.activeElement === field);
    if (open && scrollY) scrollTo(0, 0);
  };
  vv?.addEventListener("resize", look); vv?.addEventListener("scroll", look);
  field.addEventListener("focus", () => setTimeout(look, 50));
  document.addEventListener("focusout", () => { root.classList.remove("typing"); root.style.setProperty("--kb", "0px"); setTimeout(() => { if (document.activeElement?.matches?.("input")) return; root.style.transform = ""; if (scrollY || vv.offsetTop > 0) scrollTo(0, 0); }, 350); });
  if (!ios) return;
  easyTap(field, root.querySelector(".find label"));
  // With the keyboard up, a swipe over something that cannot scroll drags the page along (WebKit bug 332417).
  root.addEventListener("touchmove", (e) => {
    if (innerHeight - vv.height <= 120 || !e.cancelable) return;
    for (let el = e.target; el && el !== root; el = el.parentElement) if (el.scrollHeight > el.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(el).overflowY)) return;
    e.preventDefault();
  }, { passive: false });
}

async function begin() {
  if (!ios) document.documentElement.style.setProperty("--float", "calc(var(--bottom) + 8px)");       // above Android's own strip
  if (ios && installed && CSS.supports("anchor-name: --a")) document.documentElement.style.setProperty("--edge", "18px");   // iOS 26 and later
  const hash = location.hash;
  if (hash) history.replaceState(null, "", location.pathname + location.search);
  const fresh = parse(location.origin + "/" + hash);
  const [old, l, m, r, lt, tab, n, sn] = await Promise.all(["link", "lists", "mine", "recents", "later", "tab", "name", "seen"].map(store.get));
  const splash = $("splash"), lift = () => requestAnimationFrame(() => { splash.classList.add("go"); setTimeout(() => splash.remove(), 300); native?.ready?.(); });
  name = n || "";
  const link = fresh && fresh.room !== old?.room ? null : old;         // another TV's code: start over
  if (!link) { welcome(fresh); return lift(); }
  lists = l || {}; mine = m || {}; seen = sn || {}; recents = r || []; later = lt || [];
  root.replaceChildren(home, find, list, remote, h("div.find.off"), mini, tabs);
  const box = root.querySelector(".find");
  box.append(h("label", null, icon("search", 21), field, clear, ios && navigator.clipboard?.readText && pasted));
  buildRemote();
  field.addEventListener("input", typed);
  field.addEventListener("keydown", (e) => { if (e.key === "Enter") { field.blur(); remember(); } });
  find.scroll.addEventListener("touchmove", () => document.activeElement === field && field.blur(), { passive: true });
  const seeField = new MutationObserver(() => box.classList.toggle("off", !find.classList.contains("here")));
  seeField.observe(find, { attributes: true, attributeFilter: ["class"] });
  keyboardRoom();
  const want = new URLSearchParams(location.search);
  show(screens[want.get("tab")] ? want.get("tab") : want.has("q") || want.has("url") ? "find" : screens[tab] ? tab : "home");
  if (location.search) history.replaceState(null, "", location.pathname);
  join(link);
  drawHome(); drawList(); drawSearch(); drawMatch(); drawUpdate();
  const shared = [want.get("title"), want.get("q"), want.get("url")].filter(Boolean).join(" ");
  if (shared) look(shared);
  if (native && want.has("open")) try { openTitle({ ...JSON.parse(want.get("open")), s: undefined, e: undefined, et: undefined }); } catch { /* not a title */ }
  lift();
  news.on().then((x) => { newsOn = x; }).catch(() => {});
  opened();
  document.addEventListener("visibilitychange", () => document.hidden || opened());
  navigator.serviceWorker?.addEventListener("message", (e) => e.data === "open" && opened());
  setInterval(() => play.t && !document.hidden && clock(), 500);
  if (sessionStorage.getItem("new")) { sessionStorage.removeItem("new"); if (!name) setTimeout(() => askName(offerNews), 500); else setTimeout(offerNews, 500); }
  if (!lists.series?.length || !lists.films?.length) {
    const [a, b] = await Promise.allSettled([catalogue.popular("show"), catalogue.popular("movie")]);
    popular = { show: a.value || [], movie: b.value || [] };
    refresh();
  }
  // Pull down on For You: ask for everything again.
  home.scroll.addEventListener("touchend", () => { if (home.scroll.scrollTop < -64) { tick(); line.again(); } }, { passive: true });
}
/** A title shared from another app, or a link that was pasted: its page, or the search for its name. */
let shares = 0;
async function look(text) {
  text = String(text).slice(0, 600);
  const mine_ = ++shares, first = clean(text).slice(0, 80), link = /https?:\/\//.test(text);
  closeAll(); show("find"); setText(first); field.blur();
  if (!first) say("Looking it up");
  const got = await resolve(text, async (url) => {               // only the page knows the name: the TV reads it
    for (let i = 0; i < 40 && tv !== "on"; i++) await new Promise((r) => setTimeout(r, 200));
    return (await line.ask({ c: "page", u: url }, 15000)).t;
  });
  if (mine_ !== shares || field.value.trim() !== first) return;   // something else by now
  if (got.it) return openTitle(got.it);
  if (got.q && got.q !== first) setText(got.q.slice(0, 80));
  if (!got.q && link) say(tv === "on" ? "No title found in that link" : "The TV is needed for that link");
}
/** What was copied. The iPhone asks with its own little "Paste". */
async function paste() {
  try { const t = (await navigator.clipboard.readText()).trim(); if (t) look(t); else say("Nothing was copied"); } catch { /* not allowed, or changed their mind */ }
}

/** The Android app: the bars, the keyboard and a newer version. */
function room(top, bottom, kb) {
  const st = document.documentElement.style;
  st.setProperty("--top", top + "px"); st.setProperty("--bottom", bottom + "px"); root.style.setProperty("--kb", kb + "px");
  root.classList.toggle("typing", kb > 0 && document.activeElement === field);
}
function newer(version) {
  keepFound(version);
  const [which, when] = kept_("later").split(" ");
  if (covered() || (which === version && Date.now() - when < 864e5)) return;         // "Later": not before tomorrow
  const s = sheet("Lune " + version + " is ready", "", h("div.acts", null,
    h("button.big", { onClick: () => { s.close(); update(); } }, "Update"),
    h("button.big.second", { onClick: () => { try { localStorage.setItem("later", version + " " + Date.now()); } catch { /* fine */ } s.close(); } }, "Later")));
}

window.lune = { back, look, room, newer, say, checked: (v) => checked?.(v), open: (it) => { closeAll(); setTimeout(() => openTitle({ ...it, s: undefined, e: undefined, et: undefined }), 60); }, newsState: async () => { newsOn = await news.on(); if (newsOn) say("Notifications are on"); }, show: (id) => screens[id] && root.contains(tabs) && show(id), control: (what) => line && ask(what), wake: () => line?.wake() };
if ("serviceWorker" in navigator && !native && location.protocol === "https:") navigator.serviceWorker.register("sw.js").catch(() => {});
// A newer version of the web app comes by itself: looked for whenever the app is opened
// and now and then after that, and shown at the first quiet moment, never under a finger,
// over an open page or in the middle of a word.
if ("serviceWorker" in navigator && !native) {
  const had = !!navigator.serviceWorker.controller;
  let looked = Date.now(), touched = 0, turn = 0;
  const quiet = () => document.hidden ? !covered() : root.contains(tabs) && !covered() && Date.now() - touched > 1500 && !document.activeElement?.matches?.("input") && !field.value;
  const turnOver = () => {
    if (!newerApp || !quiet()) return;
    clearInterval(turn); newerApp = false;
    location.reload();
  };
  const seek = (after) => {
    if (document.hidden || newerApp || Date.now() - looked < after) return;
    looked = Date.now();
    navigator.serviceWorker.getRegistration().then((r) => r?.update()).catch(() => {});
  };
  for (const e of ["touchstart", "touchend", "pointerdown", "keydown"]) addEventListener(e, () => { touched = Date.now(); }, { passive: true, capture: true });
  navigator.serviceWorker.addEventListener("controllerchange", () => { if (!had) return; newerApp = true; clearInterval(turn); turn = setInterval(turnOver, 1000); turnOver(); });
  document.addEventListener("visibilitychange", () => { turnOver(); seek(60e3); });
  setInterval(() => seek(15 * 60e3), 60e3);
}
addEventListener("hashchange", () => location.hash && location.reload());
begin().catch((e) => { console.error(e); $("splash")?.remove(); });
