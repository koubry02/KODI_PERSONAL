import sys, xbmc, json
args = sys.argv[1:]
out = {}
for a in args:
    if a.startswith('run:'):
        xbmc.executebuiltin(a[4:]); out[a] = 'ran'
    elif a.startswith('bool:'):
        out[a] = xbmc.getCondVisibility(a[5:])
    elif a.startswith('label:'):
        out[a] = xbmc.getInfoLabel(a[6:])
with open('/tmp/probe.json', 'w') as fh:
    json.dump(out, fh)
