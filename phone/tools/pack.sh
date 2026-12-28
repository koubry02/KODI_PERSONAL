#!/bin/sh
# The relay and the web app as Cloudflare gets them:  sh phone/tools/pack.sh 1.12 out
set -e
here="$(cd "$(dirname "$0")/.." && pwd)"; version="$1"; out="$2"
rm -rf "$out"; mkdir -p "$out"
cp -r "$here/app" "$out/app"
cp "$here/relay/worker.js" "$here/relay/push.js" "$out/"
sed 's#"\.\./app"#"./app"#' "$here/relay/wrangler.jsonc" > "$out/wrangler.jsonc"
# The files' own print, so phones only fetch the app again when it changed.
sed -i "s/__VERSION__/$version/g" "$out/app/js/main.js" "$out/app/sw.js"
