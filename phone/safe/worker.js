// A safe for one thing: the key the Android app is signed with. It has to stay
// the same, or Android refuses updates. GitHub makes it on the first build and
// puts it here; later builds fetch it. Nobody types or sees it.
//
// It opens for one visitor only: the Lune build on the main branch of this repo.
// GitHub signs a short-lived note saying which build is asking, and the note is
// checked against GitHub's public keys. No password exists.
//   GET   the key, or 404 when there is none yet
//   PUT   {"keys": <base64>, "word": <text>}, once: it is never replaced
import { DurableObject } from "cloudflare:workers";

const ISSUER = "https://token.actions.githubusercontent.com", FOR = "lune-safe";
const REPO = "1476067497", OWNER = "66688891";           // numbers, so a renamed repo still fits and a copied name does not
const BUILD = "/.github/workflows/lune.yml@refs/heads/main", EVENTS = ["push", "workflow_dispatch"];

const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const json = (s) => JSON.parse(new TextDecoder().decode(bytes(s)));

async function who(note, keysOf, now = Date.now() / 1000) {
  const parts = String(note || "").split(".");
  if (parts.length !== 3) return "no note";
  let head, says;
  try { head = json(parts[0]); says = json(parts[1]); } catch { return "not a note"; }
  if (head.alg !== "RS256" || typeof head.kid !== "string") return "wrong kind";
  const key = (await keysOf()).find((k) => k.kid === head.kid && k.kty === "RSA");
  if (!key) return "unknown key";
  const pub = await crypto.subtle.importKey("jwk", { kty: "RSA", n: key.n, e: key.e }, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  let good = false;
  try { good = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", pub, bytes(parts[2]), new TextEncoder().encode(parts[0] + "." + parts[1])); } catch { /* not a signature */ }
  if (!good) return "not signed by GitHub";
  if (says.iss !== ISSUER || says.aud !== FOR) return "not for here";
  if (!(typeof says.exp === "number" && says.exp > now) || !(typeof says.nbf === "number" && says.nbf <= now + 60)) return "too old";
  if (String(says.repository_id) !== REPO || String(says.repository_owner_id) !== OWNER) return "another repo";
  if (says.ref !== "refs/heads/main" || !EVENTS.includes(says.event_name)) return "another branch";
  if (!String(says.workflow_ref || "").endsWith(BUILD) || !String(says.job_workflow_ref || "").endsWith(BUILD)) return "another build";
  return "";
}

const github = async () => (await (await fetch(ISSUER + "/.well-known/jwks", { cf: { cacheTtl: 300 } })).json()).keys;

export default {
  async fetch(request, env) {
    const answer = (status, text) => new Response(text, { status, headers: { "Cache-Control": "no-store" } });
    const refused = await who((request.headers.get("Authorization") || "").replace(/^Bearer /, ""), github);
    if (refused) return answer(403, "Closed");
    const safe = env.SAFE.getByName("android");
    if (request.method === "GET") {
      const kept = await safe.take();
      return kept ? answer(200, kept) : answer(404, "Empty");
    }
    if (request.method !== "PUT") return answer(405, "No");
    const text = await request.text();
    let what;
    try { what = JSON.parse(text); } catch { return answer(400, "No"); }
    if (text.length > 32768 || !/^[A-Za-z0-9+/=]{1000,}$/.test(what.keys || "") || !/^[\w-]{32,100}$/.test(what.word || "")) return answer(400, "No");
    return (await safe.keep(JSON.stringify({ keys: what.keys, word: what.word }))) ? answer(201, "Kept") : answer(409, "There is one already");
  },
};

export class Safe extends DurableObject {
  take() { return this.ctx.storage.kv.get("key") ?? null; }
  keep(text) {
    if (this.ctx.storage.kv.get("key")) return false;
    this.ctx.storage.kv.put("key", text);
    return true;
  }
}
