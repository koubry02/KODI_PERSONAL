#!/bin/sh
# On a Mac with Xcode: builds the shell, starts everything, walks through the app.
#   mac.sh OUT ["iPhone 16 Pro" ...]
set -e
here="$(cd "$(dirname "$0")" && pwd)"; out="$1"; shift; mkdir -p "$out"; work="$(mktemp -d)"
exec > "$out/log.txt" 2>&1
trap 'cat "$out/log.txt" >&2 || true' EXIT
sh "$here/prepare.sh" "$work/app"
cd "$work" && npm init -y > /dev/null && npm install --silent wrangler@4
defaults write com.apple.iphonesimulator ConnectHardwareKeyboard -bool false
app="$work/Lune.app"; mkdir -p "$app"
cat > "$app/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.koubry.lune.test</string><key>CFBundleExecutable</key><string>Lune</string><key>CFBundleName</key><string>Lune</string><key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1</string><key>MinimumOSVersion</key><string>17.0</string><key>UIDeviceFamily</key><array><integer>1</integer></array>
<key>LSRequiresIPhoneOS</key><true/><key>UILaunchScreen</key><dict/><key>UIViewControllerBasedStatusBarAppearance</key><true/><key>UISupportedInterfaceOrientations</key><array><string>UIInterfaceOrientationPortrait</string></array>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsArbitraryLoads</key><true/></dict><key>NSCameraUsageDescription</key><string>The code on the TV</string></dict></plist>
P
xcrun -sdk iphonesimulator swiftc -parse-as-library -O -target "$(uname -m)-apple-ios17.0-simulator" "$here/Shell.swift" -o "$app/Lune"
codesign -f -s - "$app"
python3 "$here/pretend.py" 9001 > /dev/null 2>&1 &
xcrun simctl list devices available | grep iPhone || true
[ $# -gt 0 ] || set -- "iPhone 16 Pro" "iPhone SE (3rd generation)"
for phone in "$@"; do
  udid=$(xcrun simctl list devices available -j | python3 -c 'import json,sys
for os, l in sorted(json.load(sys.stdin)["devices"].items(), reverse=True):
    for d in l:
        if d["name"] == sys.argv[1]: print(d["udid"]); sys.exit()' "$phone")
  [ -n "$udid" ] || udid=$(xcrun simctl create "$phone" "$phone")
  [ -n "$udid" ] || { echo "no $phone here"; continue; }
  rm -rf /tmp/faketv; mkdir -p /tmp/faketv; mkfifo /tmp/faketv/in
  (WRANGLER_SEND_METRICS=false CI=1 npx wrangler dev -c "$work/app/wrangler.jsonc" --port 8787 --persist-to /tmp/faketv/cf > "$work/wr.log" 2>&1 & echo $! > "$work/relay")
  for i in $(seq 60); do curl -s -o /dev/null http://localhost:8787/ && break; sleep 1; done
  (exec 3<> /tmp/faketv/in; LUNE_ART=http://localhost:9001/ python3 "$here/../faketv.py" http://localhost:8787 /tmp/faketv <&3 > "$work/tv.log" 2>&1 & echo $! > "$work/tv")
  xcrun simctl boot "$udid"; xcrun simctl bootstatus "$udid" -b
  xcrun simctl status_bar "$udid" override --time 21:41 --batteryState charged --batteryLevel 100 --cellularBars 4 --wifiBars 3
  xcrun simctl install "$udid" "$app"
  name=$(echo "$phone" | tr -cd 'A-Za-z0-9')
  xcrun simctl launch "$udid" com.koubry.lune.test
  (sleep 400; pkill -f screens.py) & guard=$!
  python3 "$here/screens.py" mac "$out/$name" || echo "the walk stopped"
  kill $guard || true
  # The first page as Safari shows it, before it is on the Home Screen.
  xcrun simctl openurl "$udid" "http://localhost:8787/?safari" && sleep 12 && xcrun simctl io "$udid" screenshot "$out/$name/30-safari.png" || true
  xcrun simctl shutdown "$udid"; kill "$(cat "$work/relay")" "$(cat "$work/tv")" || true; pkill workerd || true; sleep 2
  tail -5 "$work/tv.log" "$work/wr.log"
done
