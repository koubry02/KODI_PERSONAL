#!/bin/sh
# Start or stop the test Kodi on a virtual 1920x1080 screen (display :99).
# run.sh start [seconds_to_wait] | run.sh stop
stop() { pkill -9 -f kodi.bin; pkill -9 -f Xvfb; pkill -9 -f xvfb-run; sleep 2; rm -f /tmp/.X99-lock; }
case "$1" in
  stop) stop ;;
  start)
    stop
    Xvfb :99 -screen 0 1920x1080x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
    sleep 2
    DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 nohup kodi --standalone >/tmp/kodi_run.log 2>&1 &
    sleep "${2:-40}"
    curl -s -m 5 -X POST -H 'Content-Type: application/json' \
      -d '{"jsonrpc":"2.0","id":1,"method":"JSONRPC.Ping"}' http://127.0.0.1:8080/jsonrpc ;;
esac
