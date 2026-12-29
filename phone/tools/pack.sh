#!/bin/sh
# The relay and the web app as Cloudflare gets them:  sh phone/tools/pack.sh 1.12 out
set -e
here="$(cd "$(dirname "$0")/.." && pwd)"; version="$1"; out="$2"
rm -rf "$out"; mkdir -p "$out"
cp -r "$here/app" "$out/app"
cp "$here/relay/worker.js" "$here/relay/push.js" "$out/"
sed 's#"\.\./app"#"./app"#' "$here/relay/wrangler.jsonc" > "$out/wrangler.jsonc"
# The background script carries its three helpers itself (see sw.js).
{ echo "// from js/seal.js, js/store.js and js/words.js"; cat "$out/app/js/seal.js" "$out/app/js/store.js" "$out/app/js/words.js" | sed 's/^export //'; } > "$out/parts"
sed -e "/^\/\* PARTS \*\/$/{r $out/parts" -e 'd;}' "$out/app/sw.js" > "$out/sw" && mv "$out/sw" "$out/app/sw.js" && rm "$out/parts"
node --check "$out/app/sw.js"
# The files' own print, so phones only fetch the app again when it changed.
for f in "$out/app/js/main.js" "$out/app/sw.js"; do sed "s/__VERSION__/$version/g" "$f" > "$out/v" && cat "$out/v" > "$f"; done; rm "$out/v"      # sed -i differs on a Mac
