#!/usr/bin/env python3
"""Drive the test Kodi: drive.py rpc <method> '<json params>' | action <name> [...]
| shot <file.png> | window | log [n]. Actions are Kodi action names (back,
select, up, down, left, right, contextmenu, backspace...), sent like a button."""
import json, sys, subprocess, time, urllib.request

URL = 'http://127.0.0.1:8080/jsonrpc'


def rpc(method, params=None):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode()
    req = urllib.request.Request(URL, body, {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=20).read())


def main(argv):
    cmd = argv[0]
    if cmd == 'rpc':
        print(json.dumps(rpc(argv[1], json.loads(argv[2]) if len(argv) > 2 else {}))[:3000])
    elif cmd == 'action':
        for a in argv[1:]:
            if a.startswith('wait'):
                time.sleep(float(a[4:] or 1)); continue
            nav = {'up': 'Input.Up', 'down': 'Input.Down', 'left': 'Input.Left', 'right': 'Input.Right',
                   'select': 'Input.Select', 'back': 'Input.Back', 'contextmenu': 'Input.ContextMenu',
                   'info': 'Input.Info', 'home': 'Input.Home'}
            keys = {'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right', 'select': 'Return',
                    'back': 'Escape', 'backspace': 'BackSpace', 'contextmenu': 'c', 'info': 'i'}
            if a in keys:  # real key presses on the virtual screen, like buttons
                env = {'DISPLAY': ':99'}
                win = subprocess.run(['xdotool', 'search', '--class', 'kodi'], env=env,
                                     capture_output=True, text=True).stdout.split()
                if win:
                    subprocess.run(['xdotool', 'windowfocus', '--sync', win[0]], env=env)
                subprocess.run(['xdotool', 'key', keys[a]], env=env)
                time.sleep(0.6)
                continue
            try:
                if a in nav:
                    rpc(nav[a])
                else:
                    rpc('Input.ExecuteAction', {'action': a})
            except Exception as exc:
                print('action', a, 'failed:', exc)
            time.sleep(0.6)
    elif cmd == 'builtin':
        rpc('XBMC.ExecuteBuiltin' if False else 'Addons.ExecuteAddon', {}) if False else None
        print(rpc('JSONRPC.NotifyAll', {'sender': 'test', 'message': 'x'}) if False else '')
    elif cmd == 'shot':
        subprocess.run(['import', '-display', ':99', '-window', 'root', '-resize', '50%', argv[1]], check=True)
    elif cmd == 'window':
        r = rpc('GUI.GetProperties', {'properties': ['currentwindow', 'currentcontrol']})
        print(json.dumps(r.get('result')))
    elif cmd == 'log':
        n = int(argv[1]) if len(argv) > 1 else 30
        print(subprocess.run(['tail', '-n', str(n), '/root/.kodi/temp/kodi.log'], capture_output=True, text=True).stdout)




def probe(*items):
    """Run builtins / read conditions inside Kodi via script.test.probe."""
    import os
    try:
        os.remove('/tmp/probe.json')
    except OSError:
        pass
    rpc('Addons.ExecuteAddon', {'addonid': 'script.test.probe', 'params': list(items)})
    for _ in range(40):
        time.sleep(0.25)
        if os.path.exists('/tmp/probe.json'):
            return json.load(open('/tmp/probe.json'))
    return None


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'probe':
    print(json.dumps(probe(*sys.argv[2:]), indent=0))


if __name__ == '__main__' and (len(sys.argv) < 2 or sys.argv[1] != 'probe'):
    main(sys.argv[1:])
