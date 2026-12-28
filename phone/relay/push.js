// Waking a phone through Apple or Google (Web Push: RFC 8291, 8188 and 8292).
// They get a text only that phone can open, and inside it is our own sealed one:
// neither they nor this relay know what it says.
const utf8 = new TextEncoder();
const b64 = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64 = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const join = (...parts) => {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
};

// Only to those who really deliver to phones and browsers, never to an address somebody made up.
const POST = [/^web\.push\.apple\.com$/, /^fcm\.googleapis\.com$/, /^updates\.push\.services\.mozilla\.com$/, /\.notify\.windows\.com$/];
export function allowed(to) {
  try {
    const url = new URL(to);
    return url.protocol === "https:" && !url.port && !url.username && POST.some((p) => p.test(url.hostname));
  } catch { return false; }
}

export async function keyPair() {
  const pair = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
  return { own: await crypto.subtle.exportKey("jwk", pair.privateKey), open: b64(await crypto.subtle.exportKey("raw", pair.publicKey)) };
}

async function pass(to, voice, now) {
  const own = await crypto.subtle.importKey("jwk", voice.own, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const text = [{ typ: "JWT", alg: "ES256" }, { aud: new URL(to).origin, exp: Math.floor(now / 1000) + 12 * 3600, sub: "https://tv.koubry.eu.org" }]
    .map((x) => b64(utf8.encode(JSON.stringify(x)))).join(".");
  return `vapid t=${text}.${b64(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, own, utf8.encode(text)))}, k=${voice.open}`;
}

const bits = async (key, salt, info, length) => new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info },
  await crypto.subtle.importKey("raw", key, "HKDF", false, ["deriveBits"]), length * 8));

export async function hide(text, p, a) {
  const theirs = unb64(p), secret = unb64(a), curve = { name: "ECDH", namedCurve: "P-256" };
  const once = await crypto.subtle.generateKey(curve, true, ["deriveBits"]);
  const ours = new Uint8Array(await crypto.subtle.exportKey("raw", once.publicKey));
  const shared = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: await crypto.subtle.importKey("raw", theirs, curve, false, []) }, once.privateKey, 256));
  const key = await bits(shared, secret, join(utf8.encode("WebPush: info\0"), theirs, ours), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const lock = await crypto.subtle.importKey("raw", await bits(key, salt, utf8.encode("Content-Encoding: aes128gcm\0"), 16), "AES-GCM", false, ["encrypt"]);
  const iv = await bits(key, salt, utf8.encode("Content-Encoding: nonce\0"), 12);
  const hidden = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, lock, join(utf8.encode(text), new Uint8Array([2]))));
  return join(salt, new Uint8Array([0, 0, 16, 0, ours.length]), ours, hidden);
}

/** {to, p, a}: the phone's address and its two keys. The answer's number. */
export async function wake({ to, p, a }, text, voice, send = fetch) {
  if (!allowed(to)) return 400;
  const answer = await send(to, { method: "POST", redirect: "manual", body: await hide(text, p, a), headers: {
    Authorization: await pass(to, voice, Date.now()), "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", TTL: "43200", Urgency: "normal" } });
  await answer.body?.cancel();
  return answer.status;
}
