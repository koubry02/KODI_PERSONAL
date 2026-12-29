// Match: finding something to watch by swiping. The TV thinks (match.py); this page shows its cards.
//   right yes, left no, up: seen it already (leaning right: loved it, leaning left: not for me)
import { h, icon, picture, layer, root, tick, say, sheet } from "./ui.js";

const YES = 1, NO = 0, SEEN = 2, LOVED = 3, MEH = 4;
const MOODS = [["light", "Light"], ["tense", "Tense"], ["moving", "Moving"], ["big", "Epic"], ["short", "Short"]];
const FAR = 96, AHEAD = 4;
const long = (m) => (m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? " " + (m % 60) + "m" : ""}` : m ? m + "m" : "");
const names = (l) => (l.length < 2 ? l[0] || "" : l.slice(0, -1).join(", ") + " and " + l.at(-1));
const still = matchMedia("(prefers-reduced-motion: reduce)");
let open_ = null;

/** What the TV said about Match while the page is open. */
export const heard = (d) => open_?.(d);
export const isOpen = () => !!open_;

/** APP: {ask(what, patience) → answer, start(it), heart(it, on), details(it), kind, together, live, gone()} */
export function match(app) {
  if (open_) return;
  let kind = app.kind || "movie", mood = "", together = !!app.together, who = app.live.who || [], can = app.live.can || [];
  let cards = [], said = [], busy = false, dry = false, turn = 0, top = null, ending = false, resting = 0;

  const fillLine = h("i"), people = h("div.people"), stage = h("div.stack"), foot = h("div.votes");
  const KINDS = ["movie", "show"], kinds = app.switcher(["Movies", "Series"], KINDS.indexOf(kind), (i) => kind !== KINDS[i] && lay(KINDS[i], mood));
  const moods = h("div.chips.moods", null, MOODS.map(([m, t]) => h("button", { "data-m": m, onClick: () => lay(kind, mood === m ? "" : m) }, t)));
  const page = h("main.screen.match", { "aria-label": "Match" }, h("div.tint"),
    h("div.top", null, h("button.back", { "aria-label": "Close", onClick: () => here.close() }, icon("close", 21, 2.4)), kinds, people),
    h("div.heat", { "aria-hidden": "true" }, fillLine), moods, stage, foot);
  const here = layer(() => {
    open_ = null; removeEventListener("keydown", keys);
    app.ask({ c: "match", do: "out" }).catch(() => {});
    page.classList.remove("in"); setTimeout(() => page.remove(), 280);
    app.gone();
  });
  root.append(page); page.offsetHeight; page.classList.add("in");

  // ---- who is here ----
  const face = (n, off) => h("span.face" + (off ? ".off_" : ""), { "aria-hidden": "true" }, n.trim().slice(0, 1).toUpperCase() || "?");
  function drawPeople() {
    people.replaceChildren();
    if (!can.length && !who.length) return people.append(h("span"));
    people.append(h("button.with", { "aria-label": together ? (who.length ? "With " + names(who) : "Together, nobody joined yet") : "Look together", onClick: withWhom },
      together && who.length ? who.slice(0, 3).map((n) => face(n)) : icon(together ? "people" : "person", 21), together && !who.length && h("i.ring")));
  }
  function withWhom() {
    tick();
    const s = sheet(together ? (who.length ? "With " + names(who) : "Waiting for " + names(can)) : "Look together?", "",
      together ? null : h("div.acts", null, h("button.big", { onClick: () => { s.close(); begin(true); } }, "Together" + (can.length === 1 ? " with " + can[0] : ""))),
      together ? h("div.acts", null, h("button.big.second", { onClick: () => { s.close(); begin(false); } }, "Just me")) : null);
    if (together && !who.length) s.box.querySelector("h2").after(h("p", null, "They get a note when Lune is open."));
  }

  // ---- asking the TV ----
  async function ask(what, patience = 9000) {
    const now = turn;
    try { const got = await app.ask({ c: "match", ...what }, patience); return now === turn && open_ && got.ok ? got : null; } catch { return null; }
  }
  function take(got) {
    if (!got) return;
    if (got.who) who = got.who;
    if (got.can) can = got.can;
    if ("heat" in got) fillLine.style.transform = `scaleX(${Math.max(.02, got.heat / 100)})`;
    const have = new Set([...cards, ...said.map((x) => x.it)].map((x) => x.k + x.id));
    const fresh = (got.cards || []).filter((c) => !have.has(c.k + c.id));
    cards.push(...fresh);
    for (const c of fresh) if (c.p) new Image().src = c.p;
    dry = !!got.cards && !got.cards.length;
    drawPeople();
    if (got.hit) return final(got.hit, got.end);
    if (got.last) return three(got.last);
    draw();
  }
  async function begin(all) {
    turn++; together = all; cards = []; said = []; ending = false; dry = false;
    drawAll(); draw();
    const got = await ask({ do: "in", k: kind, mood, all: all ? 1 : 0 }, 25000);
    if (!got) return open_ && fail();
    kind = got.k; mood = got.mood; together = !!got.all;
    drawAll(); take(got);
    if (all && !who.length && can.length) say("Waiting for " + names(can));
  }
  async function lay(k, m) {
    turn++; kind = k; mood = m; cards = []; ending = false; tick();
    fillLine.style.transform = "scaleX(.02)";
    drawAll(); draw();
    const got = await ask({ do: "set", k, mood: m }, 25000);
    got ? take(got) : open_ && fail();
  }
  function fail() { stage.replaceChildren(h("div.none", null, h("p", null, "The TV didn't answer"), h("button.plain", { onClick: () => begin(together) }, "Try again"))); }
  function drawAll() {
    kinds.set(KINDS.indexOf(kind)); app.kept(kind);
    for (const b of moods.children) b.setAttribute("aria-pressed", b.dataset.m === mood);
    drawPeople();
  }

  // ---- the cards ----
  function make(it) {
    const pic = picture(it.p, "");
    if (pic) { pic.loading = "eager"; pic.addEventListener("error", () => pic.remove()); }
    const facts = [it.k === "show" && "Series", it.y, it.k === "movie" && long(it.len), ...(it.g || [])].filter(Boolean).join(" · ");
    const el = h("div.card", { role: "group", "aria-label": it.t }, h("b.name", null, it.t), pic, h("div.shade"),
      h("i.mark.yes", null, icon("heart", 38)), h("i.mark.no", null, icon("close", 38, 2.6)), h("i.mark.been", null, icon("check", 34, 2.8), h("span")),
      h("div.words", null, h("h2", null, it.t), h("small", null, facts), it.r ? h("small.score", null, icon("star", 15), String(it.r)) : null, h("p", null, it.x || ""), it.why && h("small.why", null, "Like " + it.why)));
    el.it = it;
    return el;
  }
  function draw() {
    if (ending) return;
    const want = cards.slice(0, 3), had = new Map([...stage.children].filter((x) => x.it && !x.gone).map((x) => [x.it.id, x]));
    for (const [id, el] of had) if (!want.some((c) => c.id === id)) el.remove();
    for (const x of [...stage.children]) if (!x.it) x.remove();
    want.forEach((it, i) => {
      const el = had.get(it.id) || make(it);
      if (!el.isConnected) stage.prepend(el);
      el.style.setProperty("--at", i); el.inert = i > 0;
      el.style.zIndex = 5 - i;
    });
    const first = want[0] && [...stage.children].find((x) => x.it?.id === want[0].id && !x.gone);
    if (first && first !== top) { top = first; hold(first); }
    if (!want.length) { top = null; stage.append(dry && !busy ? h("div.none", null, h("p", null, "That was everything"), h("button.plain", { onClick: () => lay(kind, "") }, "Start again")) : h("div.card.ghost")); }
    foot.replaceChildren(
      h("button.round.small", { "aria-label": "Take the last one back", disabled: !said.length, onClick: undo }, icon("again", 22)),
      h("button.round", { "aria-label": "No", onClick: () => vote(NO) }, icon("close", 30, 2.6)),
      h("button.round.full", { "aria-label": "Yes", onClick: () => vote(YES) }, icon("heart", 31)),
      h("button.round.small", { "aria-label": "Seen it", onClick: seen }, icon("check", 22, 2.6)));
    foot.classList.toggle("asleep", !want.length);
  }
  function seen() {
    if (!top) return;
    tick();
    const s = sheet("You've seen it", "", h("div.acts", null, h("button.big", { onClick: () => { s.close(); vote(LOVED); } }, "Loved it"),
      h("button.big.second", { onClick: () => { s.close(); vote(MEH); } }, "Not for me"), h("button.big.second", { onClick: () => { s.close(); vote(SEEN); } }, "It was fine")));
  }
  const lean = (x, y) => (y < -40 && -y > Math.abs(x) * .75 ? (x > 34 ? LOVED : x < -34 ? MEH : SEEN) : x > 0 ? YES : NO);
  function hold(el) {
    let from = null, x = 0, y = 0, t = 0, vx = 0, vy = 0, lx = 0, ly = 0, now = -1;
    const show = (v, much) => {
      el.dataset.v = much > .12 ? v : "";
      el.style.setProperty("--much", Math.min(1, much));
      if (v !== now && v >= SEEN) el.querySelector(".mark.been span").textContent = { [SEEN]: "Seen it", [LOVED]: "Loved it", [MEH]: "Not for me" }[v];
      now = v;
    };
    el.addEventListener("pointerdown", (e) => {
      if (el.gone || el !== top) return;
      from = [e.clientX, e.clientY]; [lx, ly] = from; x = y = vx = vy = 0; t = e.timeStamp;
      el.setPointerCapture(e.pointerId); el.classList.add("held");
    });
    el.addEventListener("pointermove", (e) => {
      if (!from) return;
      x = e.clientX - from[0]; y = Math.min(40, e.clientY - from[1]);
      const dt = Math.max(1, e.timeStamp - t); vx = .6 * vx + .4 * (e.clientX - lx) / dt; vy = .6 * vy + .4 * (e.clientY - ly) / dt; lx = e.clientX; ly = e.clientY; t = e.timeStamp;
      el.style.transform = `translate(${x}px, ${y}px) rotate(${x / 22}deg)`;
      const v = lean(x, y); show(v, (v >= SEEN ? -y : Math.abs(x)) / FAR);
      stage.style.setProperty("--pull", Math.min(1, Math.hypot(x, y) / 160));
    });
    const drop = (e) => {
      if (!from) return;
      from = null; el.classList.remove("held"); stage.style.setProperty("--pull", 0);
      if (e.type === "pointerup" && Math.hypot(x, y) < 8) { el.style.transform = ""; el.classList.toggle("open"); return; }
      const v = lean(x, y), fast = v >= SEEN ? vy < -.45 : v === YES ? vx > .45 : vx < -.45;
      if (e.type === "pointerup" && ((v >= SEEN ? -y : Math.abs(x)) > FAR || (fast && Math.hypot(x, y) > 30))) return vote(v, [x, y, vx, vy]);
      show(v, 0); el.style.transform = "";
    };
    el.addEventListener("pointerup", drop); el.addEventListener("pointercancel", drop);
  }
  function fly(el, v, [x = 0, y = 0] = []) {
    el.gone = true; el.style.zIndex = 9; el.dataset.v = v; el.style.setProperty("--much", 1);
    if (v >= SEEN) el.querySelector(".mark.been span").textContent = { [SEEN]: "Seen it", [LOVED]: "Loved it", [MEH]: "Not for me" }[v];
    const w = innerWidth, to = v >= SEEN ? [v === LOVED ? w * .35 : v === MEH ? -w * .35 : x, -innerHeight] : [v === YES ? w * 1.25 : -w * 1.25, y * 1.6 + 30];
    const a = el.animate([{ transform: `translate(${x}px, ${y}px) rotate(${x / 22}deg)` }, { transform: `translate(${to[0]}px, ${to[1]}px) rotate(${(to[0] - x) / 28}deg)` }],
      { duration: still.matches ? 1 : 300, easing: "cubic-bezier(.3,.3,.6,1)", fill: "forwards" });
    a.onfinish = () => el.remove();
  }
  async function vote(v, from) {
    if (!top || ending) return;
    const el = top, it = el.it;
    tick(v === YES ? "done" : "tap");
    fly(el, v, from); top = null;
    cards = cards.filter((c) => c.id !== it.id); said.push({ it, v });
    if (v === YES && !together) app.heart(it, true);
    draw();
    const want = Math.max(1, AHEAD - cards.length), now = turn;
    const got = await ask({ do: "v", id: it.id, k: it.k, v, n: want }, 20000);
    if (now === turn && open_) got ? take(got) : (say("Lost the TV for a moment"), draw());
  }
  async function undo() {
    const last = said.pop();
    if (!last || ending) return;
    tick();
    if (last.v === YES && !together) app.heart(last.it, false);
    cards.unshift(last.it); top = null;
    draw();
    const el = [...stage.children].find((x) => x.it?.id === last.it.id && !x.gone);
    el?.animate([{ transform: `translate(${last.v === NO ? -110 : 110}%, 0) rotate(${last.v === NO ? -14 : 14}deg)` }, { transform: "none" }], { duration: 300, easing: "cubic-bezier(.32,.72,0,1)" });
    ask({ do: "undo" });
  }

  // ---- the end: three left, then one ----
  function three(l) {
    if (ending === "one") return;
    ending = "three"; top = null; cards = [];
    const line = h("p.wait_"), pick = async (it, b) => {
      if (row.dataset.done) return;
      row.dataset.done = 1; tick("done");
      for (const x of row.children) x.classList.toggle("dim", x !== b);
      b.classList.add("mine");
      const got = await ask({ do: "pick", id: it.id, k: it.k }, 12000);
      if (!got) { delete row.dataset.done; for (const x of row.children) x.classList.remove("dim", "mine"); return; }
      if (got.hit) return take(got);
      line.textContent = names(got.waits || who) + (got.waits?.length > 1 ? " are choosing" : " is choosing");
    };
    const row = h("div.last", null, l.map((it) => { const b = h("button", { "aria-label": it.t, onClick: () => pick(it, b) }, h("span.pic", null, h("b.name", null, it.t), picture(it.p)), h("strong", null, it.t), h("small", null, loved(it) || [it.k === "show" ? "Series" : long(it.len), it.y].filter(Boolean).join(" · "))); return b; }));
    stage.replaceChildren(h("div.end", null, h("h1", null, "One of these?"), row, line));
    foot.replaceChildren(h("button.plain", { onClick: () => onward({ do: "none" }) }, icon("again", 20), "Try again"));
    foot.classList.remove("asleep");
    fillLine.style.transform = "scaleX(1)";
  }
  const loved = (it) => (it.fans?.length ? names(it.fans) + " loved it" : "");
  function final(it, end) {
    ending = "one"; top = null; tick("done"); clearTimeout(resting);
    if (!said.some((x) => x.it.id === it.id && x.v === YES && !together)) app.heart(it, true);
    const pic = picture(it.p, "");
    stage.replaceChildren(h("div.end.one_", null, h("span.pic", null, h("b.name", null, it.t), pic), h("h1", null, it.t),
      h("small", null, loved(it) || (together && !end ? "You both said yes".replace("both", who.length > 1 ? "all" : "both") : [it.k === "show" && "Series", it.y, it.k === "movie" && long(it.len), ...(it.g || [])].filter(Boolean).join(" · ")))));
    foot.replaceChildren(h("div.acts", null, h("button.big", { onClick: () => app.start(it) }, icon("play", 20), "Play on the TV"), h("button.big.second", { onClick: () => onward({ do: "more", n: 4 }) }, icon("again", 20), "Try again")));
    foot.classList.remove("asleep");
  }
  async function onward(what) {
    tick(); ending = false; turn++; stage.replaceChildren(); draw();
    const got = await ask(what, 20000);
    got ? take(got) : open_ && fail();
  }

  const keys = (e) => {
    if (e.target.closest?.("input") || document.querySelector(".sheet.in")) return;
    const v = { ArrowRight: YES, ArrowLeft: NO, ArrowUp: SEEN }[e.key];
    if (v != null && top) { e.preventDefault(); vote(v); }
  };
  addEventListener("keydown", keys);

  open_ = (d) => {
    if (d.back) return ending === "one" ? undefined : begin(together);          // the line was gone for a moment
    const came = (d.who || []).filter((n) => !who.includes(n)), left = who.filter((n) => !(d.who || who).includes(n));
    if (d.who) who = d.who; if (d.can) can = d.can;
    drawPeople();
    if (!together || !d.here) return;
    if (came.length) say(names(came) + " joined"); else if (left.length && !d.hit) say(names(left) + " left");
    if (d.hit) return ending === "one" ? undefined : final(d.hit, d.end);
    if (d.last) return three(d.last);
    if (d.mixed) say(d.mixed[0] + " wants " + (d.mixed[1] === "show" ? "series" : "movies") + ". Here are both");
    if (d.again) onward({ do: "more", n: 4 });
  };
  begin(together);
  return here;
}
