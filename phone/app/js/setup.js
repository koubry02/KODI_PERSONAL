// The page that helps to put Lune on the Xbox: one thing at a time, and it remembers where you were.
import { h, icon, layer, root, sheet, installed, native, tick } from "./ui.js";

const ADDRESS = "https://koubry02.github.io/Lune/";
const at = (...parts) => h("div.path", null, ...parts.flatMap((p, i) => [i > 0 && icon("right", 15, 2.4), h("b", null, p)]));
const STEPS = [
  { ico: "get", name: "Get Kodi", lines: ["On the Xbox, open the Store and search for Kodi. It is free.", "Install it and open it."] },
  { ico: "sound", name: "Set the sound", small: "Only with a soundbar or a receiver.", path: ["Xbox Settings", "General", "Volume & audio output"],
    lines: ["HDMI audio: Bitstream out", "Format: Dolby Atmos for home theater"] },
  { ico: "check", name: "Let Kodi install it", path: ["Kodi Settings", "System", "Add-ons"],
    lines: ["“Unknown sources”: turn it on, then Yes", "“Update official add-ons from”: Any repositories"], small: "Second one not there? Press the gear at the bottom left until it says Expert." },
  { ico: "add", name: "Add the address", path: ["Kodi Settings", "File manager", "Add source"],
    lines: ["Press <None> and type this, with the slash at the end:"], address: true, after: ["Call it lune and press OK"] },
  { ico: "film", name: "Install Lune", path: ["Kodi Settings", "Add-ons"],
    lines: [["Install from zip file", "lune", "repo.zip"], "Wait until it says it is installed.", ["Install from repository", "Updates", "Services", "Lune"], "Press Install, then OK to everything it brings along."] },
  { ico: "clock", name: "Let it work", lines: ["This takes 20 minutes or more. Stay in Kodi: the Xbox pauses it when you leave.", "The number can stand still for a long time. It is still working."], stuck: true },
  { ico: "again", name: "Restart Kodi, twice", lines: ["Press the Xbox button and go to Kodi", "Press Menu, choose Quit, then open Kodi again", "Do it once more"] },
  { ico: "scan", name: "Link this phone", lines: ["Setup opens by itself on the TV.", "The first page shows a code. Scan it with this phone."], last: true },
];
const stuck = () => sheet("If it is stuck", "", h("ol.steps", null, ...[
  "Look for a question on the TV that waits for an answer",
  "Give it 20 minutes",
  "Quit Kodi and open it again. What is installed stays",
  "Install these one by one, in this order: Arctic Fuse 3 (Look and feel, Skin), TMDbHelper and Jacktook (Video add-ons), a4kSubtitles (Subtitles), then Lune (Services)",
].map((x, i) => h("li", null, h("i", null, String(i + 1)), h("span", null, x)))));

const keep = (n) => { try { localStorage.setItem("setup", n); } catch { /* starts at the first one */ } };

/** SCAN: reads the code of the TV and links. Without it the last page only closes. */
export function setup(scan) {
  let now = 0;
  try { now = Math.min(STEPS.length - 1, +localStorage.getItem("setup") || 0); } catch { /* the first one */ }
  const bar = h("div.bars", { "aria-hidden": "true" }, ...STEPS.map(() => h("i"))), body = h("div.scroll"), foot = h("div.foot");
  const page = h("main.screen.setup", { "aria-label": "Put Lune on the Xbox" }, h("div.top", null, h("button.back", { "aria-label": "Close", onClick: () => here.close() }, icon("close", 21, 2.4)), bar), body, foot);
  const here = layer(() => { page.classList.remove("in"); setTimeout(() => page.remove(), 260); });
  const show = (n, way = 0) => {
    now = n; keep(n);
    const s = STEPS[n], canScan = installed || native;
    bar.childNodes.forEach((x, i) => { x.className = i < n ? "was" : i === n ? "on" : ""; });
    const list = (lines) => lines.map((x) => Array.isArray(x) ? at(...x) : h("p.line", null, x));
    const inside = h("div.one", { "data-way": way || null }, h("div.mark", null, icon(s.ico, 34)), h("div.count", null, `${n + 1} of ${STEPS.length}`), h("h1", null, s.name),
      s.path && at(...s.path), ...list(s.lines), s.address && h("div.address", null, ADDRESS.slice(0, 8), h("wbr"), ADDRESS.slice(8, -5), h("wbr"), ADDRESS.slice(-5)), ...list(s.after || []), s.small && h("p.small", null, s.small),
      s.stuck && h("button.quiet", { onClick: stuck }, "Is it stuck?"));
    body.replaceChildren(inside); body.scrollTop = 0;
    foot.replaceChildren(n > 0 && h("button.big.second.round", { "aria-label": "Back", onClick: () => { tick(); show(n - 1, -1); } }, icon("back", 24)) || "",
      s.last ? h("button.big", { onClick: () => { keep(0); here.close(); if (canScan) scan(); } }, canScan && icon("scan", 22), canScan ? "Scan" : "Done")
        : h("button.big", { onClick: () => { tick(); show(n + 1, 1); } }, "Next"));
  };
  root.append(page); show(now); page.offsetHeight; page.classList.add("in");
}
