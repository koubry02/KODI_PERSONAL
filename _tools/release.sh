#!/bin/sh
# One TV version, from here to people's Xbox:  sh _tools/release.sh "What is new, in plain words"
# Checks first (nothing leaves when one fails), then the number, the zips, the commit
# and the push; last, that what people download is what is here.
set -e
cd "$(dirname "$0")/.."
[ -n "$1" ] || { echo 'say what is new'; exit 2; }
NEWS="$1" python3 - <<'P'
import os, re
p = 'src/service.kodipersonal.setup/'
s = open(p + 'addon.xml').read()
old = re.search(r'id="service.kodipersonal.setup"[^>]*?version="([\d.]+)"', s).group(1)
new = old.rpartition('.')[0] + '.' + str(int(old.rpartition('.')[2]) + 1)
s = s.replace('version="%s"' % old, 'version="%s"' % new, 1).replace('<news>v%s\n' % old, '<news>v%s\n%s\nv%s\n' % (new, os.environ['NEWS'].strip(), old), 1)
open(p + 'addon.xml', 'w').write(s)
s = open(p + 'service.py').read()
open(p + 'service.py', 'w').write(s.replace("SERVICE_VERSION = '%s'" % old, "SERVICE_VERSION = '%s'" % new))
s = open('docs/ai/HANDOFF.md').read()
open('docs/ai/HANDOFF.md', 'w').write(s.replace('**%s**' % old, '**%s**' % new).replace('1.0.40 to ' + old, '1.0.40 to ' + new))
open('/tmp/lune_version', 'w').write(new)
print(old, 'to', new)
P
NEW=$(cat /tmp/lune_version)
python3 _tools/check.py || { git checkout -- src/service.kodipersonal.setup/addon.xml docs/ai/HANDOFF.md; echo 'not released'; exit 1; }
find src _tools -name __pycache__ -prune -exec rm -rf {} +
python3 _tools/generate_repo.py | tail -1
git checkout -- zips/resource.font.thoughtstream zips/resource.images.arctic.splash 2>/dev/null || true
[ "$(md5sum zips/addons.xml | cut -c1-32)" = "$(cut -c1-32 zips/addons.xml.md5)" ] || { echo 'zips: md5 wrong'; exit 1; }
git add -A
git commit -qm "TV $NEW: $(printf %s "$1" | head -1 | sed 's/^- //')"
git push -q origin HEAD:main 2>/dev/null || git push origin HEAD:main
HERE=$(git hash-object zips/service.kodipersonal.setup/service.kodipersonal.setup-$NEW.zip)
git fetch -q origin main
[ "$(git rev-parse FETCH_HEAD:zips/service.kodipersonal.setup/service.kodipersonal.setup-$NEW.zip)" = "$HERE" ] && echo "$NEW is out"
