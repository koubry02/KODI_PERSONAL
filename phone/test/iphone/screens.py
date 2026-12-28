"""Every screen of the app, the way a person goes through it. Pictures go to OUT.
  python3 screens.py mac OUT      the iPhone simulator (Shell.swift asks for each step)
  python3 screens.py chrome OUT   the same steps in Chrome, for a quick look
Needs the relay on 8787, the pretend TV in /tmp/faketv and pretend.py on 9001."""
import json, os, queue, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
WAY, OUT = sys.argv[1], sys.argv[2]
APP, TV = 'http://localhost:8787/', '/tmp/faketv'
os.makedirs(OUT, exist_ok=True)
notes = open(OUT + '/notes.txt', 'w', buffering=1)
def say(*a): print(*a, flush=True); print(*a, file=notes)

if WAY == 'mac':
    steps, answers = queue.Queue(), queue.Queue()
    class Web(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def reply(self, code, body=b''): self.send_response(code); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            try: self.reply(200, json.dumps(steps.get(timeout=20)).encode())
            except queue.Empty: self.reply(204)
        def do_POST(self): answers.put(self.rfile.read(int(self.headers['Content-Length'])).decode()); self.reply(200)
    threading.Thread(target=ThreadingHTTPServer(('127.0.0.1', 9000), Web).serve_forever, daemon=True).start()
    def go(to): steps.put({'go': to}); return answers.get(timeout=90)
    def js(code): steps.put({'js': code}); got = answers.get(timeout=60); return got
    def shot(name): subprocess.run(['xcrun', 'simctl', 'io', 'booted', 'screenshot', '--type=png', '%s/%s.png' % (OUT, name)], check=True, capture_output=True)
elif WAY == 'webkit':
    # The engine Safari is made from, on Linux: apt install webkit2gtk-driver, under xvfb-run.
    import base64, urllib.request
    W, H = int(os.environ.get('W', 402)), int(os.environ.get('H', 874))
    subprocess.Popen(['WebKitWebDriver', '--port=9515'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    def wd(method, path, body=None):
        r = urllib.request.Request('http://127.0.0.1:9515' + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try: return json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=60))['value']
        except urllib.error.HTTPError as e: return {'error': json.load(e)['value']['message'][:300]}
    me = '/session/' + wd('POST', '/session', {'capabilities': {'alwaysMatch': {'webkitgtk:browserOptions': {'binary': os.environ['BROWSER'], 'args': ['--automation']}}}})['sessionId']
    wd('POST', me + '/timeouts', {'script': 60000}); wd('POST', me + '/window/rect', {'x': 0, 'y': 0, 'width': W, 'height': H})
    def js(code):
        got = wd('POST', me + '/execute/async', {'script': 'const done=arguments[0];(async()=>{%s})().then(v=>done(String(v)),e=>done("ERROR "+e))' % code, 'args': []})
        return got if isinstance(got, str) else 'ERROR %s' % got
    def go(to):
        wd('POST', me + '/url', {'url': to}); js("window.errs=window.errs||[];const s=document.createElement('style');s.textContent=':root{--top:59px!important;--bottom:34px!important}';document.head.append(s)"); return 'ok'
    def shot(name):
        with open('%s/%s.png' % (OUT, name), 'wb') as fh: fh.write(base64.b64decode(wd('GET', me + '/screenshot')))
else:
    from playwright.sync_api import sync_playwright
    p = sync_playwright().start()
    d = dict(p.devices['iPhone 15 Pro']); d.pop('default_browser_type', None); d.pop('screen', None); d['viewport'] = {'width': int(os.environ.get('W', 402)), 'height': int(os.environ.get('H', 874))}
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream']); c = b.new_context(**d)
    c.add_init_script("window.errs=[];addEventListener('error',e=>errs.push(e.message));addEventListener('unhandledrejection',e=>errs.push(String(e.reason)));addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent=':root{--top:62px!important;--bottom:34px!important}';document.head.append(s)})")
    pg = c.new_page()
    def go(to): pg.goto(to); return 'ok'
    def js(code):
        try: return str(pg.evaluate('async()=>{%s}' % code))
        except Exception as e: return 'ERROR ' + str(e)[:200]
    def shot(name): pg.screenshot(path='%s/%s.png' % (OUT, name))

def wait(s): time.sleep(s)
def tv(command):
    with open(TV + '/in', 'w') as fh: fh.write(command + '\n')
def did(): return json.load(open(TV + '/did.json'))
def until(code, seconds=12):
    end = time.time() + seconds
    while time.time() < end:
        if js('return (%s)?"yes":"no"' % code) == 'yes': return True
        wait(.15)
    say('WRONG never came:', code); return False
def tap(sel, n=0):
    """Like a finger: pressed, let go, clicked."""
    got = js("""const e=document.querySelectorAll(%s)[%d]; if(!e) return 'none';
      const r=e.getBoundingClientRect(),o={bubbles:true,cancelable:true,composed:true,clientX:r.x+r.width/2,clientY:r.y+r.height/2,pointerId:1,isPrimary:true,pointerType:'touch'};
      e.dispatchEvent(new PointerEvent('pointerdown',o)); e.dispatchEvent(new PointerEvent('pointerup',o)); e.click(); return 'ok'""" % (json.dumps(sel), n))
    if got != 'ok': say('WRONG tap', sel, n, got)
def ok(what, good): say('ok   ' if good else 'WRONG', what)

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'walk.py')).read())
