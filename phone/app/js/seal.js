// How the phone and the TV talk without anyone in between reading it.
// The key K (32 bytes) goes from the TV's screen to the phone's camera only.
//   text on the line:  "<n>.<base64url(nonce 16 | proof 32 | hidden text)>"
//   hidden text = text XOR HKDF-SHA256(K, salt nonce, info "text<block>")
//   proof       = HMAC-SHA256(Kp, "<context>|<n>|" + nonce + hidden text)
// The other side is resources/lib/phoneseal.py. test/ checks one against the other.
const utf8 = new TextEncoder(), text = new TextDecoder();
const BLOCK = 8160;                       // the most HKDF gives in one go

export const b64 = (bytes) => {
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};
export const unb64 = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
export const random = (n) => crypto.getRandomValues(new Uint8Array(n));

const bits = (key, salt, info, length) =>
  crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info: utf8.encode(info) }, key, length * 8);

/** What the phone keeps: keys that cannot be read back, and its pass for the relay. */
export async function keysFrom(raw) {
  const base = await crypto.subtle.importKey("raw", raw, "HKDF", false, ["deriveBits"]);
  const none = new Uint8Array(0);
  const proof = await crypto.subtle.importKey("raw", await bits(base, none, "proof", 32),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
  return { base, proof, pass: b64(new Uint8Array(await bits(base, none, "pass", 16))) };
}

async function hide(keys, nonce, bytes) {
  const blocks = [];
  for (let i = 0; i * BLOCK < bytes.length; i++) {
    blocks.push(bits(keys.base, nonce, "text" + i, Math.min(BLOCK, bytes.length - i * BLOCK)));
  }
  const out = new Uint8Array(bytes.length);
  (await Promise.all(blocks)).forEach((block, i) => {
    const k = new Uint8Array(block);
    for (let j = 0; j < k.length; j++) out[i * BLOCK + j] = bytes[i * BLOCK + j] ^ k[j];
  });
  return out;
}

const join = (...parts) => {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
};

export async function seal(keys, context, n, what) {
  const nonce = random(16);
  const hidden = await hide(keys, nonce, utf8.encode(JSON.stringify(what)));
  const proof = await crypto.subtle.sign("HMAC", keys.proof, join(utf8.encode(`${context}|${n}|`), nonce, hidden));
  return `${n}.${b64(join(nonce, new Uint8Array(proof), hidden))}`;
}

/** {n, what}, or null when it was not made with our key for this moment. */
export async function open(keys, context, line) {
  try {
    const dot = line.indexOf("."), n = Number(line.slice(0, dot)), all = unb64(line.slice(dot + 1));
    if (!Number.isSafeInteger(n) || all.length < 48) return null;
    const nonce = all.subarray(0, 16), hidden = all.subarray(48);
    const good = await crypto.subtle.verify("HMAC", keys.proof, all.subarray(16, 48),
      join(utf8.encode(`${context}|${n}|`), nonce, hidden));
    return good ? { n, what: JSON.parse(text.decode(await hide(keys, nonce, hidden))) } : null;
  } catch { return null; }
}
