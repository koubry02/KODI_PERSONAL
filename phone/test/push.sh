#!/bin/sh
# A notification as Apple and Google get it: only the phone can open it, and
# they can check who sent it.  Needs python3 with cryptography.
set -e
cd "$(dirname "$0")/.."
cat > /tmp/lune_push.mjs <<'JS'
import { readFileSync, writeFileSync } from "node:fs";
writeFileSync("/tmp/lune_push_lib.mjs", readFileSync(process.argv[2]));
const p = await import("/tmp/lune_push_lib.mjs");
const [open, secret] = process.argv.slice(3), sent = [];
const send = async (to, how) => { sent.push({ to, head: how.headers, body: Buffer.from(how.body).toString("base64"), way: how.method, follow: how.redirect }); return { status: 201 }; };
const voice = await p.keyPair(), to = "https://web.push.apple.com/abc";
if ((await p.wake({ to, p: open, a: secret }, '{"m":"1.é月"}', voice, send)) !== 201) process.exit(1);
for (const bad of ["http://web.push.apple.com/x", "https://evil.test/x", "https://web.push.apple.com.evil.test/", "https://web.push.apple.com:8443/", "https://a@web.push.apple.com/", "https://127.0.0.1/", "nonsense", "", null]) {
  if ((await p.wake({ to: bad, p: open, a: secret }, "x", voice, send)) !== 400) { console.error("WRONG sent to " + bad); process.exit(1); }
}
if (sent.length !== 1) process.exit(1);
console.log(JSON.stringify({ ...sent[0], open: voice.open }));
JS
python3 - "$PWD/relay/push.js" <<'PY'
import base64, json, subprocess, sys, time, os
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b'=').decode()
un = lambda s: base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))
raw = lambda k: k.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
curve, own, secret = ec.SECP256R1(), ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
got = json.loads(subprocess.check_output(['node', '/tmp/lune_push.mjs', sys.argv[1], b64(raw(own.public_key())), b64(secret)]))
body = base64.b64decode(got['body'])
salt, size, n = body[:16], int.from_bytes(body[16:20], 'big'), body[20]
theirs, hidden = body[21:21 + n], body[21 + n:]
assert size == 4096 and n == 65
hkdf = lambda key, salt, info, length: HKDF(hashes.SHA256(), length, salt, info).derive(key)
shared = own.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(curve, theirs))
key = hkdf(shared, secret, b'WebPush: info\0' + raw(own.public_key()) + theirs, 32)
text = AESGCM(hkdf(key, salt, b'Content-Encoding: aes128gcm\0', 16)).decrypt(hkdf(key, salt, b'Content-Encoding: nonce\0', 12), hidden, None)
assert text == '{"m":"1.é月"}'.encode() + b'\2', text
print('ok the phone opens it')
word = got['head']['Authorization']
assert word.startswith('vapid t=')
t, k = word[8:].split(', k=')
head, says, sign = t.split('.')
s = un(sign)
ec.EllipticCurvePublicKey.from_encoded_point(curve, un(k)).verify(encode_dss_signature(int.from_bytes(s[:32], 'big'), int.from_bytes(s[32:], 'big')), (head + '.' + says).encode(), ec.ECDSA(hashes.SHA256()))
says = json.loads(un(says))
assert k == got['open'] and says['aud'] == 'https://web.push.apple.com' and time.time() < says['exp'] < time.time() + 86400 and says['sub'].startswith('https://')
print('ok signed by us, for Apple only, for a few hours')
assert got['way'] == 'POST' and got['follow'] == 'manual' and got['head']['Content-Encoding'] == 'aes128gcm' and int(got['head']['TTL']) > 0
print('ok nothing goes to an address somebody made up')
PY
