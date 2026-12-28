// The live line to the TV, through the relay. See seal.js for how it is hidden.
import { seal, open, random, b64 } from "./seal.js";
import * as store from "./store.js";

const WAITS = [250, 800, 2000, 5000, 10000, 20000];
export const UNPAIRED = 4003;

export class Line extends EventTarget {
  constructor(link, name) {
    super();
    Object.assign(this, { link, name, tries: 0, asked: new Map(), number: 0, mail: [], state: "off", chain: Promise.resolve() });
  }

  async start() {
    this.mail = (await store.get("mail")) || [];
    this.last = (await store.get("mailNumber")) || 0;
    addEventListener("online", () => this.again());
    addEventListener("offline", () => { this.drop(); this.set("offline"); });
    document.addEventListener("visibilitychange", () => (document.hidden ? this.rest() : this.wake()));
    addEventListener("pageshow", () => this.wake());
    this.connect();
  }

  set(state) {
    if (state === this.state) return;
    this.state = state;                       // offline | off (TV) | joining | on
    this.dispatchEvent(new CustomEvent("state", { detail: state }));
  }

  /** Back from the pocket: the old line is often dead without saying so. */
  wake() {
    clearTimeout(this.resting);
    const ws = this.ws;
    if (!ws || ws.readyState > 1) return this.again();
    if (ws.readyState !== 1) return;
    ws.send("p");
    clearTimeout(this.proof);
    this.proof = setTimeout(() => this.again(), 1200);
  }

  rest() {
    clearTimeout(this.resting);
    this.resting = setTimeout(() => { if (document.hidden) this.drop(); }, 60_000);
  }

  drop() {
    const ws = this.ws;
    this.ws = null;
    clearInterval(this.beat);
    clearTimeout(this.proof);
    if (ws) { ws.onclose = ws.onmessage = ws.onopen = null; try { ws.close(); } catch { /* gone */ } }
    for (const { bad } of this.asked.values()) bad(new Error("line"));
    this.asked.clear();
    this.session = null;
  }

  again() {
    clearTimeout(this.timer);
    this.tries = 0;
    this.drop();
    this.connect();
  }

  connect() {
    if (this.over || this.ws) return;
    if (!navigator.onLine) return this.set("offline");
    const ws = this.ws = new WebSocket(`${this.link.host.replace(/^http/, "ws")}/live`,
      ["lune1", this.link.room, this.link.phone, this.link.keys.pass]);
    const slow = setTimeout(() => { if (ws.readyState === 0) this.lost(ws); }, 8000);
    ws.onopen = () => {
      clearTimeout(slow);
      this.tries = 0;
      this.flush();
      this.dispatchEvent(new Event("open"));
      this.beat = setInterval(() => {
        ws.send("p");
        clearTimeout(this.proof);
        this.proof = setTimeout(() => this.lost(ws), 6000);
      }, 20_000);
    };
    ws.onmessage = (e) => {
      if (e.data === "o") return clearTimeout(this.proof);
      this.chain = this.chain.then(() => (ws === this.ws ? this.hear(JSON.parse(e.data)) : null)).catch((x) => console.warn(x));
    };
    ws.onclose = (e) => { clearTimeout(slow); this.lost(ws, e.code); };
  }

  lost(ws, code) {
    if (ws !== this.ws) return;
    this.drop();
    if (code === UNPAIRED) {
      this.over = true;
      return this.dispatchEvent(new Event("unpaired"));
    }
    this.set(navigator.onLine ? "off" : "offline");
    if (document.hidden) return;
    this.timer = setTimeout(() => this.connect(), WAITS[Math.min(this.tries++, WAITS.length - 1)]);
  }

  async hear(msg) {
    if (msg.tv === 1) await this.hello();
    else if (msg.tv === 0) { this.session = null; this.set("off"); }
    if (msg.kept) {
      const got = await open(this.link.keys, "keep", msg.kept);
      if (got && got.n > ((await store.get("keptAt")) || 0)) {
        await store.put("keptAt", got.n);
        this.dispatchEvent(new CustomEvent("heard", { detail: { ...got.what, kept: got.n * 1000 } }));
      }
    }
    if (msg.voice) this.dispatchEvent(new CustomEvent("voice", { detail: msg.voice }));
    if (msg.news) this.dispatchEvent(new CustomEvent("news", { detail: msg.news }));
    if ("push" in msg) this.dispatchEvent(new CustomEvent("push", { detail: msg.push }));
    if (msg.safe || msg.full) {
      this.mail = this.mail.filter((m) => m.ref !== (msg.safe || msg.full));
      await store.put("mail", this.mail);
      this.dispatchEvent(new Event("mail"));
    }
    if (typeof msg.m !== "string") return;
    const s = this.session;
    if (!s) return;
    if (!s.down) {
      const got = await open(this.link.keys, "hello:" + s.a, msg.m);
      if (!got || s !== this.session) return;
      Object.assign(s, { up: `up:${s.a}:${got.what.b}`, down: `down:${s.a}:${got.what.b}`, heard: 0, said: 0 });
      return this.set("on");
    }
    const got = await open(this.link.keys, s.down, msg.m);
    if (!got || got.n <= s.heard) return;
    s.heard = got.n;
    if ("r" in got.what) {
      const wait = this.asked.get(got.what.r);
      this.asked.delete(got.what.r);
      clearTimeout(wait?.timer);
      wait?.good(got.what);
    } else this.dispatchEvent(new CustomEvent("heard", { detail: got.what }));
  }

  async hello() {
    const s = this.session = { a: b64(random(16)) }, ws = this.ws;
    this.set("joining");
    const m = await seal(this.link.keys, "hi", 0, { a: s.a, name: this.name, v: 1 });
    if (ws === this.ws) ws.send(JSON.stringify({ m }));
  }

  /** Ask the TV to do something. Resolves with its answer, throws when it is not there. */
  async ask(what, patience = 6000) {
    const s = this.session;
    if (this.state !== "on" || !s?.up) throw new Error("off");
    const r = ++this.number, n = ++s.said, ws = this.ws;
    const answer = new Promise((good, bad) => {
      const timer = setTimeout(() => { this.asked.delete(r); bad(new Error("slow")); }, patience);
      this.asked.set(r, { good, bad, timer });
    });
    answer.catch(() => {});
    // Sealing takes a moment and may finish out of order: one after the other.
    this.out = (this.out || Promise.resolve()).then(async () => {
      const m = await seal(this.link.keys, s.up, n, { ...what, r });
      if (ws === this.ws && ws.readyState === 1) ws.send(JSON.stringify({ m }));
    }).catch(() => {});
    return answer;
  }

  /** To the relay itself, about notifications. Nothing in it is a secret. */
  plain(what) {
    if (this.ws?.readyState !== 1) return false;
    this.ws.send(JSON.stringify(what));
    return true;
  }

  /** For the TV whenever it is on: kept here until the relay has it. */
  async post(what) {
    const n = this.last = Math.max(this.last + 1, Math.floor(Date.now() / 1000) - 1.7e9);
    await store.put("mailNumber", n);
    this.mail.push({ ref: b64(random(9)), n, what });
    await store.put("mail", this.mail);
    this.flush();
  }

  async flush() {
    const ws = this.ws;
    if (ws?.readyState !== 1) return;
    for (const { ref, n, what } of [...this.mail]) {
      const m = await seal(this.link.keys, "mail", n, what);
      if (ws === this.ws && ws.readyState === 1) ws.send(JSON.stringify({ ref, m }));
    }
  }
}
