// Small tools the screens are made of: elements, icons, layers, sheets, messages.
export const native = window.LuneAndroid || null;               // the Android app around this page
export const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
export const android = /Android/.test(navigator.userAgent);
export const installed = !!native || navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
export const root = document.getElementById("app");

/** h("div.a.b", {props}, children): text is always text, never markup. */
export function h(name, props, ...kids) {
  const [tag, ...classes] = name.split(".");
  const el = document.createElement(tag || "div");
  if (classes.length) el.className = classes.join(" ");
  if (tag === "button") el.type = "button";
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("aria-") && v != null) { el.setAttribute(k, String(v)); continue; }
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "style") for (const [a, b] of Object.entries(v)) el.style.setProperty(a, b);
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(3).filter((x) => x != null && x !== false && x !== "" && x !== 0));
  return el;
}

const ICONS = {
  home: '<path class="f" d="M4 10.6 11 4.7a1.5 1.5 0 0 1 2 0l7 5.9V19a1.5 1.5 0 0 1-1.5 1.5H15V15h-6v5.5H5.5A1.5 1.5 0 0 1 4 19z"/>',
  search: '<circle cx="10.8" cy="10.8" r="6.3"/><path d="M15.6 15.6 20.5 20.5"/>',
  heart: '<path class="f" d="M12 20S4 15.2 4 9.4A4.4 4.4 0 0 1 12 6.9 4.4 4.4 0 0 1 20 9.4C20 15.2 12 20 12 20z"/>',
  remote: '<rect class="f" x="7" y="3" width="10" height="18" rx="4.2"/><circle cx="12" cy="8.6" r="1.9" style="fill:var(--hole,none)"/>',
  back: '<path d="M14.5 5 7.5 12l7 7"/>', up: '<path d="m5 15 7-7 7 7"/>', down: '<path d="m5 9 7 7 7-7"/>',
  left: '<path d="m15 5-7 7 7 7"/>', right: '<path d="m9 5 7 7-7 7"/>', close: '<path d="M6 6l12 12M18 6 6 18"/>',
  play: '<path d="M7 4.7v14.6a1 1 0 0 0 1.5.9l12-7.3a1 1 0 0 0 0-1.8l-12-7.3A1 1 0 0 0 7 4.7z" fill="currentColor" stroke="none"/>',
  pause: '<rect x="5.5" y="4" width="4.6" height="16" rx="1.5" fill="currentColor" stroke="none"/><rect x="13.9" y="4" width="4.6" height="16" rx="1.5" fill="currentColor" stroke="none"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor" stroke="none"/>',
  clock: '<circle cx="12" cy="12" r="8.2"/><path d="M12 7.5V12l3 2"/>', check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  share: '<path d="M12 14.5V3.5M8.3 7 12 3.3 15.7 7M7 10.5H6A1.5 1.5 0 0 0 4.5 12v7A1.5 1.5 0 0 0 6 20.5h12a1.5 1.5 0 0 0 1.5-1.5v-7a1.5 1.5 0 0 0-1.5-1.5h-1"/>',
  gear: '<path d="M4 7.5h9M19 7.5h1M4 16.5h1M11 16.5h9"/><circle cx="16" cy="7.5" r="2.6"/><circle cx="8" cy="16.5" r="2.6"/>',
  person: '<circle cx="12" cy="8" r="3.8"/><path d="M4.8 20c.6-4 3.4-6 7.2-6s6.6 2 7.2 6"/>',
  subs: '<rect x="3" y="5" width="18" height="14" rx="3.5"/><path d="M7 14.5h4M14 14.5h3M7 11h2M12 11h5"/>',
  sound: '<path d="M4 9.7v4.6h3.4L12 18V6L7.4 9.7z"/><path d="M15.4 9a4.2 4.2 0 0 1 0 6M17.9 6.6a7.6 7.6 0 0 1 0 10.8"/>',
  next: '<path d="M5.5 5.2v13.6a.9.9 0 0 0 1.4.7l9.6-6.8a.9.9 0 0 0 0-1.4L6.900 4.500a.9.9 0 0 0-1.400.7z" fill="currentColor" stroke="none"/><path d="M19 5v14"/>',
  bell: '<path d="M6.5 10a5.5 5.5 0 0 1 11 0c0 5 2 6.5 2 6.5h-15s2-1.5 2-6.5z"/><path d="M10 19.5a2.2 2.2 0 0 0 4 0"/>',
  add: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8.5v7M8.5 12h7"/>',
  code: '<path d="m8.5 7.5-4.5 4.5 4.5 4.5M15.5 7.5 20 12l-4.5 4.5"/>', flag: '<path d="M6 21V4.5M6 5c4-2 7 2 12 0v8.5c-5 2-8-2-12 0"/>', out: '<path d="M9 6.5h8.5V15M17 7 7 17"/>',
  get: '<path d="M12 4v10.5M7.7 10.7 12 15l4.3-4.3M5 19.5h14"/>',
  view: '<rect x="8.5" y="8.5" width="11" height="11" rx="2.6"/><path d="M15.5 5.6A1.6 1.6 0 0 0 14 4.5H6.100a1.6 1.6 0 0 0-1.6 1.6V14a1.6 1.6 0 0 0 1.1 1.5"/>', menu: '<path d="M5 7.2h14M5 12h14M5 16.8h14"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.01"/>', film: '<rect x="4" y="5" width="16" height="14" rx="3"/><path d="m10.5 9.5 4 2.5-4 2.5z"/>',
  scan: '<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2M4 12h16"/>',
  again: '<path d="M5 12a7 7 0 1 0 2.3-5.2L5 9"/><path d="M5 4.5V9h4.5"/>',
  people: '<circle cx="9" cy="8.5" r="3.4"/><path d="M3 19.5c.5-3.600 2.700-5.400 6-5.400s5.500 1.800 6 5.400"/><path d="M15.200 5.400a3.400 3.400 0 0 1 0 6.200M17.300 14.500c2.100.700 3.300 2.400 3.700 5"/>',
  star: '<path d="m12 3.600 2.600 5.300 5.800.8-4.200 4.100 1 5.800-5.200-2.700-5.200 2.700 1-5.800L3.600 9.700l5.800-.8z" fill="currentColor" stroke="none"/>',
  cards: '<rect x="8.500" y="5" width="10" height="14" rx="2.600" transform="rotate(9 13.500 12)"/><path d="M6.900 6.300 5.600 6.600a2.300 2.300 0 0 0-1.700 2.800l1.900 7.800"/>',
  tv: '<rect x="3" y="5" width="18" height="12" rx="2.5"/><path d="M8.5 20.5h7"/>', trash: '<path d="M5 7h14M9.5 7V4.5h5V7M7 7l1 13h8l1-13"/>',
};
export function icon(name, size = 24, width = 2) {
  const box = document.createElement("div");
  box.innerHTML = `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
  return box.firstChild;
}

export function picture(url, alt = "") {
  if (!/^https:\/\//.test(url || "")) return null;
  const img = h("img", { alt, decoding: "async", loading: "lazy", referrerpolicy: "no-referrer" });
  img.onload = () => img.classList.add("in");
  img.onerror = () => img.remove();
  img.src = url;
  if (img.complete && img.naturalWidth) img.classList.add("in");
  return img;
}

/** A tick under the finger where the phone lets us (Android; Apple does not). */
export function tick(kind = "tap") {
  if (native?.tick) native.tick(kind);
  else if (android && navigator.vibrate && navigator.userActivation?.hasBeenActive !== false) navigator.vibrate(kind === "done" ? [10, 40, 14] : 8);
}

// ---- layers: whatever covers something else, closed by back, a swipe or a button ----
const stack = [];
const byHistory = !ios && !native;      // the phone's own back button; an iPhone app has none
export function layer(hide) {
  const it = { hide };
  stack.push(it);
  if (byHistory) history.pushState({ n: stack.length }, "");
  it.close = (how) => {
    const at = stack.indexOf(it);
    if (at < 0) return;
    if (byHistory) { it.how = how; history.go(at - stack.length); } else unwind(at, how);
  };
  return it;
}
function unwind(to, how) {
  while (stack.length > to) { const it = stack.pop(); it.hide(it.how ?? how); }
}
addEventListener("popstate", (e) => unwind(e.state?.n || 0));
export const closeAll = () => stack[0]?.close("fast");
export const covered = () => stack.length;
export function back() {                // called by the Android app
  if (!stack.length) return false;
  stack[stack.length - 1].close();
  return true;
}

// ---- a sheet from below, dragged down to close ----
export function sheet(title, text, ...content) {
  const body = h("div.body", null, ...content);
  const box = h("div.sheet", { role: "dialog", "aria-modal": "true", "aria-label": title }, title && h("h2", null, title), text && h("p", null, text), body);
  const veil = h("div.veil");
  root.append(veil, box);
  const it = layer(() => {
    veil.classList.remove("in"); box.classList.remove("in", "held");
    document.activeElement?.blur?.();
    setTimeout(() => { veil.remove(); box.remove(); }, 380);
  });
  veil.onclick = () => it.close();
  box.offsetHeight;                     // eslint-disable-line no-unused-expressions
  veil.classList.add("in"); box.classList.add("in");
  let from = null, last = 0, when = 0, speed = 0;
  box.addEventListener("touchstart", (e) => { from = body.scrollTop <= 0 || !body.contains(e.target) ? e.touches[0].clientY : null; last = from; when = e.timeStamp; speed = 0; }, { passive: true });
  box.addEventListener("touchmove", (e) => {
    if (from == null) return;
    const y = e.touches[0].clientY, d = y - from;
    speed = (y - last) / Math.max(1, e.timeStamp - when); last = y; when = e.timeStamp;
    if (d > (e.target.closest?.("input") ? 24 : 10) || box.classList.contains("held")) {
      if (e.cancelable) e.preventDefault();
      box.classList.add("held");
      box.style.setProperty("--drag", Math.max(0, d) + "px");
      veil.style.opacity = String(Math.max(0, 1 - d / box.offsetHeight));
    }
  }, { passive: false });
  const drop = () => {
    if (from == null || !box.classList.contains("held")) return;
    const d = last - from;
    box.classList.remove("held"); veil.style.opacity = ""; from = null;
    if (d > box.offsetHeight / 3 || speed > 0.6) it.close(); else box.style.setProperty("--drag", "0px");
  };
  box.addEventListener("touchend", drop); box.addEventListener("touchcancel", drop);
  it.box = box;
  return it;
}
export const choice = (label, small, pick, { mark, ico, value, danger } = {}) =>
  h("button.line-item" + (danger ? ".danger" : ""), { onClick: pick }, ico && icon(ico, 23), h("span", null, label, small && h("small", null, small)), value && h("em", null, value), mark && icon("check", 22, 2.6));

/** A line with a switch that moves at once; WORK may take a moment. */
export function toggle(label, on, work, ico) {
  const el = h("button.line-item.toggle", { role: "switch", "aria-checked": on, onClick: () => {
    const now = el.getAttribute("aria-checked") !== "true";
    el.setAttribute("aria-checked", now); tick();
    Promise.resolve(work(now)).then((is) => typeof is === "boolean" && el.setAttribute("aria-checked", is));
  } }, ico && icon(ico, 23), h("span", null, label), h("i.knob"));
  return el;
}

let quiet;
export function say(text) {
  const there = document.querySelector(".say.in");
  clearTimeout(quiet);
  const leave = (box) => { quiet = setTimeout(() => { box.classList.remove("in"); setTimeout(() => box.remove(), 420); }, 2600); };
  if (there) {                          // one pill: it stays, and only its words change
    if (there.textContent !== text) there.textContent = text;
    return leave(there);
  }
  document.querySelectorAll(".say").forEach((x) => x.remove());
  const box = h("div.say", { role: "status" }, text);
  root.append(box);
  box.offsetHeight;                     // eslint-disable-line no-unused-expressions
  box.classList.add("in");
  leave(box);
}

/** Tap, and hold for more, without a hold also counting as a tap. */
export function press(el, tap, hold) {
  let timer, held = false, x = 0, y = 0;
  const off = () => { clearTimeout(timer); el.classList.remove("pressed"); };
  el.addEventListener("pointerdown", (e) => {
    held = false; x = e.clientX; y = e.clientY;
    el.classList.add("pressed");
    if (hold) timer = setTimeout(() => { held = true; el.classList.remove("pressed"); tick("hold"); hold(); }, 420);
  });
  el.addEventListener("pointermove", (e) => { if (Math.hypot(e.clientX - x, e.clientY - y) > 9) off(); });
  for (const end of ["pointerup", "pointercancel", "pointerleave"]) el.addEventListener(end, off);
  el.addEventListener("contextmenu", (e) => e.preventDefault());
  el.addEventListener("click", (e) => { if (held) { held = false; e.preventDefault(); return; } tap(e); });
  return el;
}
