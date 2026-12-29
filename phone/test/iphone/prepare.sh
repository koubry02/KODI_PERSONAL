#!/bin/sh
# A copy of the app and the relay for tests, with the pretend catalogue and posters:
#   prepare.sh FOLDER     then: npx wrangler dev -c FOLDER/wrangler.jsonc --port 8787
set -e
here="$(cd "$(dirname "$0")/../.." && pwd)"; out="$1"
sh "$here/tools/pack.sh" 0 "$out"
sed 's/"compatibility_date": "[^"]*"/"compatibility_date": "2026-11-01"/;/"routes"/d' "$out/wrangler.jsonc" > "$out/w" && mv "$out/w" "$out/wrangler.jsonc"
edit() { sed "$1" "$2" > "$out/w" && mv "$out/w" "$2"; }
edit 's#https://v3-cinemeta.strem.io#http://localhost:9001#;s#/^http:/, "https:"#/^x/, ""#' "$out/app/js/catalogue.js"
edit 's#/^https:\\/\\//.test(url || "")#/^http/.test(url || "")#' "$out/app/js/ui.js"
edit 's#^export const installed = #export const installed = !location.search.includes("safari") \&\& (true || #;' "$out/app/js/ui.js"
edit 's#\(export const installed = .*\);$#\1);#' "$out/app/js/ui.js"
edit "s#img-src 'self' https:#img-src 'self' http://localhost:9001 https:#;s#connect-src 'self'#connect-src 'self' http://localhost:9001 ws://localhost:8787#" "$out/app/_headers"
edit 's/finish(false), 15000/finish(false), 120000/' "$out/app/js/main.js"        # a borrowed Mac can be very slow
