#!/bin/sh
# The phone app on this computer, against a paper TV, without the internet.
#   sh phone/test/run.sh start            relay on :8787 and the TV (commands go to /tmp/faketv/in)
#   sh phone/test/run.sh cases [name]     every case, one after the other; prints what is wrong
#   sh phone/test/run.sh tour             every page on three phones, measured, one sheet of pictures each
#   sh phone/test/run.sh press SEED SECS  random taps, swipes, a cut line, no internet
#   sh phone/test/run.sh stop
# Needs node (npx wrangler), python3 with playwright and pillow, and Chrome.
here="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p /tmp/lune_shots
stop() { pkill workerd; pkill -f "[w]rangler dev"; pkill -f "[f]aketv.py"; sleep 0.4; }
start() {
  stop; rm -rf /tmp/faketv; mkdir -p /tmp/faketv
  sed 's/"compatibility_date": "[^"]*"/"compatibility_date": "2026-11-01"/;/"routes"/d' "$here/relay/wrangler.jsonc" \
    | sed "s#\"worker.js\"#\"$here/relay/worker.js\"#;s#\"../app\"#\"$here/app\"#" > /tmp/faketv/wrangler.jsonc
  (cd /tmp/faketv && WRANGLER_SEND_METRICS=false CI=1 setsid nohup npx wrangler dev -c /tmp/faketv/wrangler.jsonc --port 8787 --persist-to /tmp/faketv/cf > /tmp/faketv/relay.log 2>&1 &)
  for _ in $(seq 80); do curl -s -o /dev/null http://localhost:8787/ && break; sleep 0.25; done
  mkfifo /tmp/faketv/in
  (setsid nohup sh -c "cat <> /tmp/faketv/in | python3 $here/test/faketv.py http://localhost:8787 /tmp/faketv" > /tmp/faketv/tv.log 2>&1 &)
  sleep 1.5
}
case "$1" in
  start) start ;;
  stop) stop ;;
  cases) bad=0
    for f in "$here"/test/cases/${2:-}*.py; do
      start; n=$(basename "$f" .py); timeout 100 python3 "$f" > /tmp/lune_shots/$n.txt 2>&1; code=$?
      if [ $code -ne 0 ] || grep -q "WRONG\|Traceback" /tmp/lune_shots/$n.txt; then bad=$((bad+1)); echo "WRONG $n"; grep "WRONG\|Error\|error" /tmp/lune_shots/$n.txt | head -6 | cut -c1-240; else echo "ok    $n"; fi
    done; echo "$bad wrong"; [ $bad = 0 ] ;;
  tour) start; python3 -u "$here/test/tour.py" ;;
  press) start; python3 "$here/test/press.py" "$2" "$3" ;;
  *) sed -n 2,9p "$0" ;;
esac
