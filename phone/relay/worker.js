// Lune relay: carries sealed messages between one TV and its phones, and serves
// the phone app. It cannot read what it carries (see phone/README.md, "Safety").
//
//   GET /live   WebSocket. Sec-WebSocket-Protocol: lune1, <room>, <who>, <pass>
//               who: "tv" or a phone's id. pass: made from a key the relay never sees.
//   the rest    files of the app
import { DurableObject } from "cloudflare:workers";
import { wake, keyPair } from "./push.js";

const ROOM = /^[\w-]{22}$/, WHO = /^(tv|[\w-]{6})$/, PASS = /^[\w-]{22,43}$/;
const MAX_PHONE = 16 * 1024, MAX_TV = 512 * 1024, MAX_PHONES = 12;
const MAX_MAIL = 300;             // hearts waiting for the TV, per phone
const MAX_LINES = 6;              // open lines per phone (the app and Android's own)
const QUIET = 70_000;             // the TV pings every 25 s; silent for longer: gone
const FORGET = 180 * 86400_000;   // a TV not seen for half a year: empty the room

const MAX_NEWS = 60, MAX_NOTE = 2800;      // notifications waiting for their hour, per phone; letters in one
const LATE = 12 * 3600_000, KEPT = 24 * 3600_000;

const UNPAIRED = 4003, REPLACED = 4001, FULL = 4008;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // Which town the TV is in, for its weather: said to the one who asks, kept nowhere.
    if (url.pathname === "/where") return Response.json({ city: request.cf?.city || "", lat: request.cf?.latitude, lon: request.cf?.longitude }, { headers: { "Cache-Control": "no-store" } });
    if (url.pathname !== "/live") return env.ASSETS.fetch(request);
    if (request.headers.get("Upgrade") !== "websocket") return new Response("Lune", { status: 426 });
    const parts = (request.headers.get("Sec-WebSocket-Protocol") || "").split(",").map((s) => s.trim());
    const [name, room, who, pass] = parts;
    if (parts.length !== 4 || name !== "lune1" || !ROOM.test(room) || !WHO.test(who) || !PASS.test(pass)) {
      return new Response("No", { status: 400 });
    }
    if (env.GATE) {
      const { success } = await env.GATE.limit({ key: request.headers.get("CF-Connecting-IP") || "?" });
      if (!success) return new Response("Slow down", { status: 429 });
    }
    return env.ROOMS.getByName(room).fetch(request);
  },
};

const hash = async (text) => {
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
};

export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.kv = ctx.storage.kv;
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("p", "o"));
  }

  tables() {
    this.sql.exec(`CREATE TABLE IF NOT EXISTS tv (one INTEGER PRIMARY KEY, pass TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS phones (id TEXT PRIMARY KEY, pass TEXT NOT NULL, kept TEXT);
      CREATE TABLE IF NOT EXISTS mail (id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, ref TEXT NOT NULL,
        m TEXT NOT NULL, UNIQUE (phone, ref));
      CREATE TABLE IF NOT EXISTS news (phone TEXT NOT NULL, at INTEGER NOT NULL, m TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (phone, at));
      CREATE TABLE IF NOT EXISTS push (phone TEXT PRIMARY KEY, target TEXT NOT NULL);`);
  }

  known() {
    return this.sql.exec("SELECT name FROM sqlite_master WHERE name = 'tv'").toArray().length > 0;
  }

  async fetch(request) {
    const [, , who, pass] = request.headers.get("Sec-WebSocket-Protocol").split(",").map((s) => s.trim());
    const proof = await hash(pass);
    let refused = 0;
    if (who === "tv") {
      this.tables();
      const row = this.sql.exec("SELECT pass FROM tv").toArray()[0];
      if (!row) this.sql.exec("INSERT INTO tv VALUES (1, ?)", proof);   // the first one owns the room
      else if (row.pass !== proof) refused = UNPAIRED;
      if (!refused) { this.kv.put("seen", Date.now()); await this.plan(); }
    } else {
      const row = this.known() && this.sql.exec("SELECT pass FROM phones WHERE id = ?", who).toArray()[0];
      if (!row || row.pass !== proof) refused = UNPAIRED;
      else if (this.ctx.getWebSockets(who).length >= MAX_LINES) refused = FULL;
    }
    const [client, server] = Object.values(new WebSocketPair());
    const answer = new Response(null, { status: 101, webSocket: client, headers: { "Sec-WebSocket-Protocol": "lune1" } });
    if (refused) {
      server.accept();
      server.close(refused, "no");
      return answer;
    }
    if (who === "tv") {
      for (const old of this.ctx.getWebSockets("tv")) this.shut(old, REPLACED);
      this.ctx.acceptWebSocket(server, ["tv"]);
      server.serializeAttachment({ who, since: Date.now() });
      for (const ws of this.phones()) {
        const { line, who: phone } = ws.deserializeAttachment();
        this.send(server, { open: line, phone });
        this.send(ws, { tv: 1 });
      }
      for (const { id, phone, m } of this.sql.exec("SELECT id, phone, m FROM mail ORDER BY id")) {
        this.send(server, { mail: id, phone, m });
      }
    } else {
      const line = crypto.randomUUID().slice(0, 8);
      this.ctx.acceptWebSocket(server, [who, "line:" + line, "phone"]);
      server.serializeAttachment({ who, line });
      const { kept } = this.sql.exec("SELECT kept FROM phones WHERE id = ?", who).one();
      const tv = this.tv();
      this.send(server, { tv: tv ? 1 : 0, ...(kept ? { kept } : {}) });
      if (tv) this.send(tv, { open: line, phone: who });
    }
    return answer;
  }

  phones() {
    return this.ctx.getWebSockets("phone").filter((ws) => ws.readyState === 1);
  }

  /** The TV's line, or null. A console put to sleep never says goodbye. */
  tv() {
    for (const ws of this.ctx.getWebSockets("tv")) {
      if (ws.readyState !== 1) continue;
      const last = this.ctx.getWebSocketAutoResponseTimestamp(ws);
      if (Date.now() - Math.max(last ? last.getTime() : 0, ws.deserializeAttachment().since) < QUIET) return ws;
      this.shut(ws, REPLACED);
    }
    return null;
  }

  send(ws, what) {
    try { ws.send(JSON.stringify(what)); } catch { /* it just left */ }
  }

  shut(ws, code) {
    try { ws.close(code, "bye"); } catch { /* already gone */ }
  }

  webSocketMessage(ws, data) {
    const { who, line } = ws.deserializeAttachment();
    if (typeof data !== "string" || data.length > (who === "tv" ? MAX_TV : MAX_PHONE)) return this.shut(ws, 1009);
    let msg;
    try { msg = JSON.parse(data); } catch { return this.shut(ws, 1007); }
    if (!msg || typeof msg !== "object") return this.shut(ws, 1007);
    if (who === "tv") {
      if (this.ctx.getWebSockets("tv").at(-1) === ws || ws.readyState === 1) this.fromTv(msg);
    } else this.fromPhone(ws, who, line, msg);
  }

  fromTv(msg) {
    if (msg.phones && typeof msg.phones === "object") return this.setPhones(msg.phones);
    if (typeof msg.news === "string" && Array.isArray(msg.list)) return this.setNews(msg.news, msg.list);
    if (typeof msg.m === "string") {
      if (typeof msg.to === "string") for (const ws of this.ctx.getWebSockets("line:" + msg.to)) this.send(ws, { m: msg.m });
      if (typeof msg.keep === "string") this.sql.exec("UPDATE phones SET kept = ? WHERE id = ?", msg.m, msg.keep);
    }
    if (Number.isInteger(msg.done)) this.sql.exec("DELETE FROM mail WHERE id = ?", msg.done);
    if (typeof msg.drop === "string") for (const ws of this.ctx.getWebSockets("line:" + msg.drop)) this.shut(ws, 1000);
  }

  /** {id: hash of its pass}: who may come in. A phone left out is cut off at once. */
  setPhones(phones) {
    const wanted = Object.entries(phones).filter(([id, pass]) => WHO.test(id) && id !== "tv" && /^[0-9a-f]{64}$/.test(pass)).slice(0, MAX_PHONES);
    const names = new Set(wanted.map(([id]) => id));
    for (const { id } of this.sql.exec("SELECT id FROM phones").toArray()) {
      if (names.has(id)) continue;
      this.sql.exec("DELETE FROM phones WHERE id = ?", id);
      for (const table of ["mail", "news", "push"]) this.sql.exec(`DELETE FROM ${table} WHERE phone = ?`, id);
      for (const ws of this.ctx.getWebSockets(id)) this.shut(ws, UNPAIRED);
    }
    for (const [id, pass] of wanted) {
      this.sql.exec("INSERT INTO phones (id, pass) VALUES (?1, ?2) ON CONFLICT (id) DO UPDATE SET pass = ?2", id, pass);
    }
    const tv = this.tv();
    if (tv) this.send(tv, { phones: names.size });
  }

  /** What to tell a phone and when, as the TV knows it now: [[time, sealed], ...]. */
  setNews(phone, list) {
    if (!this.sql.exec("SELECT id FROM phones WHERE id = ?", phone).toArray().length) return;
    const now = Date.now();
    this.ctx.storage.transactionSync(() => {
      this.sql.exec("DELETE FROM news WHERE phone = ? AND at > ? AND tries = 0", phone, now);
      for (const [at, m] of list.slice(0, MAX_NEWS)) {
        if (Number.isInteger(at) && at > now && at < now + 90 * 86400_000 && typeof m === "string" && m.length <= MAX_NOTE) {
          this.sql.exec("INSERT OR REPLACE INTO news (phone, at, m) VALUES (?, ?, ?)", phone, at, m);
        }
      }
    });
    return this.plan();
  }

  /** A phone wants its notifications here (Apple's or Google's address for it), or no more. */
  async setPush(ws, who, push) {
    this.tables();
    if (push === 0) return void this.sql.exec("DELETE FROM push WHERE phone = ?", who);
    if (typeof push !== "object" || !push || JSON.stringify(push).length > 1500) return;
    this.sql.exec("INSERT OR REPLACE INTO push VALUES (?, ?)", who, JSON.stringify({ to: push.to, p: push.p, a: push.a }));
    // The first one at once: the phone made it itself, and sees that it works.
    const said = typeof push.m === "string" && push.m.length <= MAX_NOTE ? await this.tell(who, push.m) : 0;
    this.send(ws, { push: said });
  }

  /** Through Apple or Google to the phone. The answer's number; a phone that is gone is forgotten. */
  async tell(who, m) {
    const [row] = this.sql.exec("SELECT target FROM push WHERE phone = ?", who).toArray();
    if (!row) return 0;
    const said = await wake(JSON.parse(row.target), JSON.stringify({ m }), await this.voice()).catch(() => 599);
    if (said === 400 || said === 404 || said === 410) this.sql.exec("DELETE FROM push WHERE phone = ? AND target = ?", who, row.target);
    return said;
  }

  /** The key pair Apple and Google know this room by; made here, once. */
  async voice() {
    const had = this.kv.get("voice");
    if (had) return had;
    const made = await keyPair();
    if (!this.kv.get("voice")) this.kv.put("voice", made);
    return this.kv.get("voice");
  }

  /** One alarm for all: the next notification, or the day to forget a TV that never came back. */
  async plan() {
    const [{ at }] = this.sql.exec("SELECT MIN(at) AS at FROM news WHERE tries >= 0 AND phone IN (SELECT phone FROM push)").toArray();
    const forget = (this.kv.get("seen") || Date.now()) + FORGET;
    await this.ctx.storage.setAlarm(Math.max(Date.now() + 500, Math.min(at ?? forget, forget)));
  }

  fromPhone(ws, who, line, msg) {
    if ("push" in msg) return this.setPush(ws, who, msg.push).then(() => this.plan());
    if (msg.ask === "voice") return this.voice().then((v) => this.send(ws, { voice: v.open }));
    if (msg.ask === "news") {
      this.tables();
      return this.send(ws, { news: this.sql.exec("SELECT at, m FROM news WHERE phone = ? ORDER BY at", who).toArray().map((r) => [r.at, r.m]) });
    }
    if (typeof msg.m !== "string") return;
    const tv = this.tv();
    if (typeof msg.ref === "string" && msg.ref.length <= 24) {
      // Something for the TV to do now or when it is switched on.
      const { n } = this.sql.exec("SELECT COUNT(*) AS n FROM mail WHERE phone = ?", who).one();
      if (n >= MAX_MAIL) return this.send(ws, { full: msg.ref });
      this.sql.exec("INSERT OR IGNORE INTO mail (phone, ref, m) VALUES (?, ?, ?)", who, msg.ref, msg.m);
      const row = this.sql.exec("SELECT id FROM mail WHERE phone = ? AND ref = ?", who, msg.ref).one();
      this.send(ws, { safe: msg.ref });
      if (tv) this.send(tv, { mail: row.id, phone: who, m: msg.m });
    } else if (tv) this.send(tv, { from: line, phone: who, m: msg.m });
    else this.send(ws, { tv: 0 });
  }

  webSocketClose(ws, code) {
    const { who, line } = ws.deserializeAttachment() || {};
    this.shut(ws, code === 1005 || code === 1006 ? 1000 : code);
    if (who === "tv") {
      if (!this.ctx.getWebSockets("tv").some((other) => other !== ws && other.readyState === 1)) {
        for (const phone of this.phones()) this.send(phone, { tv: 0 });
      }
    } else if (line) {
      const tv = this.tv();
      if (tv) this.send(tv, { close: line });
    }
  }

  webSocketError(ws) {
    this.webSocketClose(ws, 1011);
  }

  async alarm() {
    const now = Date.now();
    if (this.tv()) this.kv.put("seen", now);
    if (now - (this.kv.get("seen") || 0) >= FORGET) {
      for (const ws of this.ctx.getWebSockets()) this.shut(ws, UNPAIRED);
      return this.ctx.storage.deleteAll();
    }
    this.tables();
    this.sql.exec("DELETE FROM news WHERE at < ?", now - KEPT);
    const due = this.sql.exec("SELECT phone, at, m, tries FROM news WHERE tries >= 0 AND at <= ? AND phone IN (SELECT phone FROM push) ORDER BY at", now).toArray();
    for (const { phone, at, m, tries } of due) {
      // Done before it is sent: never the same one twice, whatever happens.
      this.sql.exec("UPDATE news SET tries = -1 WHERE phone = ? AND at = ?", phone, at);
      if (now - at > LATE) continue;
      const said = await this.tell(phone, m);
      if ((said === 429 || said >= 500) && tries < 3) {
        const later = now + 600_000 * (tries + 1);
        this.sql.exec("INSERT OR IGNORE INTO news (phone, at, m, tries) VALUES (?, ?, ?, ?)", phone, later, m, tries + 1);
      }
    }
    await this.plan();
  }
}
