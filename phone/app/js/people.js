// Who's that: the people in a title, and what of yours you know them from (people.py on the TV).
import { h, picture, layer, root, tick, icon } from "./ui.js";

const kept = new Map();                 // a title's faces, while the app is open
const key = (it) => [it.k, it.id, it.s ?? "", it.e ?? ""].join(":");
const still = matchMedia("(prefers-reduced-motion: reduce)");

/** A row that shows itself once the TV has told who is in it.
 *  APP: {ask(what, patience), poster(it), swipeBack} */
export function cast(app) {
  const row = h("div.row"), el = h("section.part.cast.off", null, h("h2", null, app.head || "Who's that"), row);
  let now = "";
  const draw = (it, got) => {
    row.scrollLeft = 0;
    row.replaceChildren(...got.cast.map((p) => {
      const b = h("button.who", { "data-id": p.id, "aria-label": p.r ? `${p.n}, ${p.r}` : p.n, onClick: () => { tick(); person(app, p, it); } },
        face(p), h("strong", null, p.n), h("small", null, p.r || ""), h("em"));
      return b;
    }));
    el.classList.remove("off");
    known(got);
  };
  const known = (got) => { for (const b of row.children) { const l = got.known?.[b.dataset.id]; b.lastChild.textContent = l ? "Seen in " + l[0] : ""; } };
  /** IT: the title, or null when there is nobody to show. */
  el.show = async (it) => {
    const id = it?.id ? key(it) : "";
    if (id === now) return;
    now = id;
    if (!id) return el.classList.add("off");
    let got = kept.get(id);
    if (!got) {
      el.classList.add("off");
      try {
        const said = await app.ask({ c: "cast", k: it.k, id: String(it.id), s: it.s, e: it.e }, 20000);
        if (!said.ok || !said.cast?.length) return;
        got = { cast: said.cast };
        if (kept.size > 30) kept.clear();
        kept.set(id, got);
      } catch { if (now === id) now = ""; return; }           // the line was gone: again next time
    }
    if (now !== id) return;
    draw(it, got);
    if (got.known) return;
    try {
      const said = await app.ask({ c: "known", k: it.k, id: String(it.id), ids: got.cast.slice(0, 8).map((p) => p.id) }, 40000);
      if (said.ok) { got.known = said.known || {}; if (now === id) known(got); }
    } catch { /* the faces are enough */ }
  };
  return el;
}

const face = (p) => { const pic = picture(p.p); return h("span.face_", null, h("b", null, p.n.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase()), pic); };

/** One person: what you have seen, then the rest. */
function person(app, p, it) {
  const mine = h("section.part.off", null, h("h2", null, "You've seen"), h("div.row")), rest = h("section.part.off", null, h("h2", null, "More"), h("div.grid")), wait = h("div.wait");
  const el = h("main.screen.page.person", { "aria-label": p.n },
    h("div.scroll", null, h("div.top_", null, face(p), h("h1", null, p.n), p.r && h("p", null, p.r, h("i", null, " in " + it.t))), wait, mine, rest),
    h("button.back", { "aria-label": "Back", onClick: () => here.close() }, icon("back", 24, 2.4)));
  const ease = "cubic-bezier(.32,.72,0,1)";
  const here = layer((how) => {
    el.style.pointerEvents = "none";
    if (how === "fast" || still.matches) return el.remove();
    el.style.transform = "";
    el.animate([{ transform: `translateX(${(el.x || 0) * 100}%)` }, { transform: "translateX(100%)" }], { duration: 300, easing: ease, fill: "forwards" }).onfinish = () => el.remove();
  });
  root.append(el);
  if (!still.matches) el.animate([{ transform: "translateX(100%)" }, { transform: "none" }], { duration: 420, easing: ease });
  app.swipeBack(el, null, () => here.close("swiped"));
  app.ask({ c: "person", id: p.id }, 30000).catch(() => null).then((got) => {
    wait.remove();
    if (!el.isConnected) return;
    if (!got?.ok || !(got.mine?.length || got.rest?.length)) return el.querySelector(".scroll").append(h("p.none", null, got?.ok ? "Nothing found" : "The TV didn't answer"));
    const fill = (part, l) => { if (l?.length) { part.lastChild.replaceChildren(...l.map((x) => app.poster(x))); part.classList.remove("off"); } };
    fill(mine, got.mine); fill(rest, got.rest);
    if (!got.mine?.length) rest.firstChild.textContent = "Movies and series";
  });
}
