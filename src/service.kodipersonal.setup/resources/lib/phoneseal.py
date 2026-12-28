# -*- coding: utf-8 -*-
# KODI_PERSONAL build: how the TV and a phone talk without anyone in between
# reading it (phone/README.md, "Safety"). The other side is phone/app/js/seal.js.
#
#   key K (32 bytes), from the TV's screen to the phone's camera only
#   text on the line:  "<n>.<base64url(nonce 16 | proof 32 | hidden text)>"
#   hidden text = text XOR HKDF-SHA256(K, salt nonce, info "text<block>")
#   proof       = HMAC-SHA256(Kp, "<context>|<n>|" + nonce + hidden text)
#
# Only hashlib and hmac: Kodi on the Xbox has no other cipher.
import base64
import hashlib
import hmac
import json
import os

BLOCK = 8160


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def unb64(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def _mac(key, data):
    return hmac.new(key, data, hashlib.sha256).digest()


def _hkdf(key, salt, info, length):
    info = info.encode('ascii')
    start = hmac.new(_mac(salt or b'\0' * 32, key), b'', hashlib.sha256)
    out, last, i = [], b'', 0
    while i * 32 < length:
        i += 1
        turn = start.copy()
        turn.update(last + info + bytes((i,)))
        last = turn.digest()
        out.append(last)
    return b''.join(out)[:length]


class Keys(object):
    def __init__(self, raw):
        self.raw = raw
        self.proof = _hkdf(raw, b'', 'proof', 32)
        self.passed = b64(_hkdf(raw, b'', 'pass', 16))

    def pass_hash(self):
        """What the relay gets to know, to recognise the phone's pass."""
        return hashlib.sha256(self.passed.encode('ascii')).hexdigest()


def _hide(keys, nonce, data):
    if not data:
        return b''
    pad = b''.join(_hkdf(keys.raw, nonce, 'text{}'.format(i), min(BLOCK, len(data) - i * BLOCK))
                   for i in range((len(data) + BLOCK - 1) // BLOCK))
    return (int.from_bytes(data, 'big') ^ int.from_bytes(pad, 'big')).to_bytes(len(data), 'big')


def seal(keys, context, n, what):
    nonce = os.urandom(16)
    hidden = _hide(keys, nonce, json.dumps(what, separators=(',', ':')).encode('utf-8'))
    proof = _mac(keys.proof, '{}|{}|'.format(context, n).encode('utf-8') + nonce + hidden)
    return '{}.{}'.format(n, b64(nonce + proof + hidden))


def open_(keys, context, line):
    """(n, what), or None when it was not made with this key for this moment."""
    try:
        n, _, rest = line.partition('.')
        n, data = int(n), unb64(rest)
        if len(data) < 48:
            return None
        nonce, proof, hidden = data[:16], data[16:48], data[48:]
        if not hmac.compare_digest(proof, _mac(keys.proof, '{}|{}|'.format(context, n).encode('utf-8') + nonce + hidden)):
            return None
        return n, json.loads(_hide(keys, nonce, hidden).decode('utf-8'))
    except Exception:
        return None
