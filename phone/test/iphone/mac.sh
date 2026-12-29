#!/bin/sh
# On a Mac with Xcode: builds the shell, starts everything, walks through the app.
#   mac.sh OUT ["iPhone 16 Pro" ...]
set -e
here="$(cd "$(dirname "$0")" && pwd)"; out="$1"; shift; mkdir -p "$out"; work="$(mktemp -d)"
exec 9>&2 > "$out/log.txt" 2>&1
trap 'cat "$out/log.txt" >&9 || true' EXIT          # not into itself: that never ends and fills the disk
sh "$here/prepare.sh" "$work/app"
step() { echo "== $(date +%H:%M:%S) $*"; }
limit() { perl -e 'alarm shift; exec @ARGV' "$@"; }
# The newest Xcode that is here: it has to know the iPhones that are here.
new=$(ls -d /Applications/Xcode_[0-9]*.app 2>/dev/null | sort -V | tail -1); [ -z "$new" ] || export DEVELOPER_DIR="$new/Contents/Developer"
step "$(uname -m) $(xcodebuild -version | tr '\n' ' ')"
cd "$work" && npm init -y > /dev/null && npm install --silent wrangler@4
# The project of the taps (brew would build this tool from its source on an Intel Mac).
gen=$(command -v xcodegen || true)
if [ -z "$gen" ]; then curl -sSfL -o x.zip https://github.com/yonaskolb/XcodeGen/releases/latest/download/xcodegen.zip && unzip -q x.zip -d xg && gen="$work/xg/xcodegen/bin/xcodegen"; fi
(cd "$here/touch" && mkdir -p build && "$gen" generate --quiet)
step "building the taps"; limit 900 xcodebuild build-for-testing -quiet -project "$here/touch/Touch.xcodeproj" -scheme Touch -destination "generic/platform=iOS Simulator" -derivedDataPath "$work/dd" CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=NO ARCHS="$(uname -m)" 2>&1 | tail -30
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
[ $# -gt 0 ] || [ -z "$TOUCH_ONLY" ] || set -- "iPhone 16 Pro Max"
[ $# -gt 0 ] || set -- "iPhone 16 Pro" "iPhone SE (3rd generation)"
fresh_tv() {
  [ ! -f "$work/tv" ] || kill "$(cat "$work/tv")" || true
  rm -rf /tmp/faketv/[!c]* /tmp/faketv/in; mkdir -p /tmp/faketv; mkfifo /tmp/faketv/in
  (exec 3<> /tmp/faketv/in; LUNE_ART=http://localhost:9001/ python3 "$here/../faketv.py" http://localhost:8787 /tmp/faketv <&3 > "$work/tv.log" 2>&1 & echo $! > "$work/tv"); sleep 4
}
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
  step "starting $phone $udid"; xcrun simctl boot "$udid"; limit 600 xcrun simctl bootstatus "$udid" -b || true; step started
  xcrun simctl status_bar "$udid" override --time 21:41 --batteryState charged --batteryLevel 100 --cellularBars 4 --wifiBars 3
  xcrun simctl install "$udid" "$app"
  name=$(echo "$phone" | tr -cd 'A-Za-z0-9')
  xcrun simctl launch "$udid" com.koubry.lune.test
  (sleep 400; pkill -f screens.py) & guard=$!
  [ -n "$TOUCH_ONLY" ] || python3 "$here/screens.py" mac "$out/$name" || echo "the walk stopped"
  kill $guard || true
  # The first page as Safari shows it, before it is on the Home Screen.
  [ -n "$TOUCH_ONLY" ] || xcrun simctl openurl "$udid" "http://localhost:8787/?safari" && sleep 12 && xcrun simctl io "$udid" screenshot "$out/$name/30-safari.png" || true
  # Real fingers on every text box: in the shell, then as the app on the Home Screen.
  mkdir -p "$out/$name"
  xcrun simctl spawn "$udid" defaults write com.apple.keyboard.preferences DidShowContinuousPathIntroduction -bool true || true
  xcrun simctl spawn "$udid" defaults write com.apple.Preferences DidShowContinuousPathIntroduction -bool true || true
  for test in testShell testHomeScreen; do
    step $test
    fresh_tv; echo pair > /tmp/faketv/in
    for i in $(seq 40); do [ -s /tmp/faketv/link.txt ] && break; sleep .3; done
    link=$(cat /tmp/faketv/link.txt)
    # On the Home Screen there is no camera here: the app starts with the link.
    if [ $test = testHomeScreen ]; then python3 -c 'import json,sys; p=sys.argv[1]; m=json.load(open(p)); m["start_url"]="/"+sys.argv[2][sys.argv[2].index("#"):]; json.dump(m,open(p,"w"))' "$work/app/app/manifest.webmanifest" "$link"; sleep 3; fi
    TEST_RUNNER_LINK="$link" TEST_RUNNER_OUT="$out/$name" limit 900 xcodebuild test-without-building -project "$here/touch/Touch.xcodeproj" -scheme Touch -destination "id=$udid" -derivedDataPath "$work/dd" -parallel-testing-enabled NO -only-testing:Touch/Touch/$test > "$out/$name/$test.txt" 2>&1 || echo "$test: not all fine"
    tail -c 3000 "$out/$name/$test.txt"
  done
  cat "$out/$name/touch.txt" || true
  xcrun simctl shutdown "$udid"; kill "$(cat "$work/relay")" "$(cat "$work/tv")" || true; pkill workerd || true; sleep 2
  tail -5 "$work/tv.log" "$work/wr.log"
done
