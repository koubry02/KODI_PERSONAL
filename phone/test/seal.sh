#!/bin/sh
# Both sides of the line understand each other, and nobody else.
set -e
cd "$(dirname "$0")/.."
python3 - <<'PY' > /tmp/lune_seal.json
import sys, json, time
sys.path.insert(0, '../src/service.kodipersonal.setup/resources/lib')
import phoneseal as s
k = s.Keys(bytes(range(32)))
big = {'rows': ['Présage é 月 %d' % i for i in range(4000)]}
t = time.time(); line = s.seal(k, 'keep', 7, big)
print(json.dumps({'pass': k.passed, 'small': s.seal(k, 'a', 1, {'x': 'é月'}), 'big': line, 'n': len(json.dumps(big)), 'ms': (time.time() - t) * 1000}))
PY
cat > /tmp/lune_seal.mjs <<'JS'
import { readFileSync } from "node:fs";
const s = await import(process.argv[2]);
const t = JSON.parse(readFileSync("/tmp/lune_seal.json"));
const k = await s.keysFrom(Uint8Array.from({ length: 32 }, (_, i) => i));
const ok = (name, good) => { if (!good) { console.error("FAIL " + name); process.exit(1); } console.error("ok " + name); };
ok("same pass", k.pass === t.pass);
ok("small", (await s.open(k, "a", t.small)).what.x === "é月");
const big = await s.open(k, "keep", t.big);
ok(`big, ${t.n} letters, ${t.ms.toFixed(0)} ms to hide`, big.n === 7 && big.what.rows.length === 4000);
ok("other context refused", (await s.open(k, "b", t.small)) === null);
ok("other number refused", (await s.open(k, "a", "2" + t.small.slice(1))) === null);
ok("other key refused", (await s.open(await s.keysFrom(s.random(32)), "a", t.small)) === null);
const bent = t.small.slice(0, -2) + (t.small.at(-2) === "A" ? "B" : "A") + t.small.at(-1);
ok("changed text refused", (await s.open(k, "a", bent)) === null);
console.log(await s.seal(k, "up", 3, { hello: "là 月", list: [1, 2, 3] }));
JS
node /tmp/lune_seal.mjs "$PWD/app/js/seal.js" > /tmp/lune_back.txt
python3 - <<'PY'
import sys
sys.path.insert(0, '../src/service.kodipersonal.setup/resources/lib')
import phoneseal as s
k = s.Keys(bytes(range(32)))
assert s.open_(k, 'up', open('/tmp/lune_back.txt').read().strip()) == (3, {'hello': 'là 月', 'list': [1, 2, 3]})
print('ok back on the TV')
PY
