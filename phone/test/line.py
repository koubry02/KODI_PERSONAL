"""What the relay and the TV must refuse, and what must arrive. Needs the relay
and the pretend TV running (see faketv.py):  python3 phone/test/line.py RELAY FOLDER"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'src', 'service.kodipersonal.setup', 'resources', 'lib'))
import phoneseal as seal, wsline  # noqa: E401,E402
RELAY, HOME = sys.argv[1], sys.argv[2]
bad = 0
def check(what, good):
    global bad
    bad += not good
    print('ok   ' if good else 'WRONG', what)
def tv(command):
    with open(HOME + '/in', 'w') as fh: fh.write(command + '\n')
def did():
    time.sleep(0.12)                    # it is written every 50 ms
    return json.load(open(HOME + '/did.json'))
def until(test, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if test(): return True
        time.sleep(0.05)
    return False
def code_of(room, who, word):
    """How the relay closes on somebody."""
    try:
        line = wsline.Line(RELAY + '/live', ['lune1', room, who, word])
        while line.ready(1.5): line.read()
        line.close()
        return 0
    except wsline.Closed as exc: return exc.code
def pair():
    if os.path.exists(HOME + '/link.txt'): os.remove(HOME + '/link.txt')
    tv('pair'); until(lambda: os.path.exists(HOME + '/link.txt')); time.sleep(0.3)
    room, phone, key = open(HOME + '/link.txt').read().split('#p=')[1].split('.')
    return room, phone, seal.Keys(seal.unb64(key))
class Phone(object):
    def __init__(self, room, phone, keys, name='Test'):
        self.keys, self.n = keys, 0
        self.line = wsline.Line(RELAY + '/live', ['lune1', room, phone, keys.passed])
        self.sent = []
        a = seal.b64(os.urandom(16))
        self.hi = json.dumps({'m': seal.seal(keys, 'hi', 0, {'a': a, 'name': name})})
        self.line.send(self.hi)
        hello = seal.open_(keys, 'hello:' + a, self.text())
        self.up, self.down = 'up:%s:%s' % (a, hello[1]['b']), 'down:%s:%s' % (a, hello[1]['b'])
    def text(self):
        while True:
            assert self.line.ready(5), 'silence'
            msg = json.loads(self.line.read())
            if 'm' in msg: return msg['m']
    def say(self, what, n=None):
        self.n += 1
        self.sent.append(json.dumps({'m': seal.seal(self.keys, self.up, n or self.n, what)}))
        self.line.send(self.sent[-1])
    def ask(self, what):
        r = int(time.time() * 1000) % 10 ** 9
        self.say(dict(what, r=r))
        while True:
            got = seal.open_(self.keys, self.down, self.text())[1]
            if got.get('r') == r: return got

room, one, keys = pair()
word = seal.b64(os.urandom(16))
check('a stranger is refused', code_of(room, 'aaaaaa', word) == 4003)
check('the right phone with a wrong pass is refused', code_of(room, one, word) == 4003)
check('nobody can pose as the TV', code_of(room, 'tv', word) == 4003)
check('an unknown room is refused', code_of(seal.b64(os.urandom(16)), 'aaaaaa', word) == 4003)
until(lambda: did()['line'])
p = Phone(room, one, keys, 'One [B]$INFO[x]')
check('linked, name made harmless', until(lambda: did()['phones'] and '[' not in did()['phones'][-1] and '$' not in did()['phones'][-1]))
check('pause', p.ask({'c': 'pause'})['ok'] == 1)
before = len(did()['did'])
for text in p.sent: p.line.send(text)
time.sleep(0.6)
check('a copy of an old message does nothing', len(did()['did']) == before)
q = Phone(room, one, keys)
before = len(did()['did'])
for text in p.sent: q.line.send(text)
time.sleep(0.6)
check('nor on another line', len(did()['did']) == before)
other = seal.Keys(os.urandom(32))
q2 = Phone(room, one, keys); q2.keys = other
before = len(did()['did']); q2.say({'c': 'key', 'k': 'home'}); time.sleep(0.5)
check('a message made with another key does nothing', len(did()['did']) == before)
for what in ({'c': 'exec', 'x': 'Quit()'}, {'c': 'key', 'k': 'Quit'}, {'c': 'watch', 'k': 'movie', 'id': '603,x)'}, {'c': 'watch', 'k': 'movie', 'im': 'tt1&x=1'},
             {'c': 'watch', 'k': 'plugin', 'id': '603'}, {'c': 'watch', 'k': 'show', 'id': '603', 's': '1', 'e': '../'}, {'c': 'seek', 'to': 'nan'}, {'c': None}, {}):
    before = [x for x in did()['did'] if not x.startswith('Player.')]
    try: got = p.ask(what)['ok']
    except AssertionError: got = 0
    time.sleep(0.15)
    check('refused: ' + json.dumps(what), not got and [x for x in did()['did'] if not x.startswith('Player.')] == before)
check('off Continue Watching', p.ask({'c': 'unwatch', 'k': 'show', 'id': '100'})['ok'] == 1 and p.ask({'c': 'unwatch', 'k': 'show', 'id': '1)x'})['ok'] == 0)
check('still fine after that', p.ask({'c': 'play'})['ok'] == 1)
mail = json.dumps({'ref': 'r1', 'm': seal.seal(keys, 'mail', 5, {'c': 'heart', 'on': 1, 'k': 'movie', 'id': '777', 't': 'Night Ferry'})})
hearts = lambda: json.load(open(HOME + '/hearts.json')) if os.path.exists(HOME + '/hearts.json') else {'on': {}, 'off': {}}
p.line.send(mail); check('a heart', until(lambda: 'movie:777' in hearts()['on']))
p.line.send(json.dumps({'ref': 'r2', 'm': seal.seal(keys, 'mail', 6, {'c': 'heart', 'on': 0, 'k': 'movie', 'id': '777', 't': 'Night Ferry'})}))
check('taken off', until(lambda: 'movie:777' in hearts()['off']))
p.line.send(mail.replace('r1', 'r3')); time.sleep(0.8)
check('an old heart sent again does nothing', 'movie:777' in hearts()['off'])
room2, two, keys2 = pair()
s = Phone(room2, two, keys2, 'Two')
check('two phones at once', until(lambda: did()['here'] >= 2) and p.ask({'c': 'tracks'})['ok'] == 1 and s.ask({'c': 'tracks'})['ok'] == 1)
mine = seal.open_(keys2, 'mail', json.loads(mail)['m'])
check('one phone cannot read the other', mine is None)
left = len(did()['phones']); s.say({'c': 'bye'})
check('one leaves, the other stays', until(lambda: len(did()['phones']) == left - 1) and p.ask({'c': 'tracks'})['ok'] == 1)
check('the one that left is refused', until(lambda: code_of(room2, two, keys2.passed) == 4003))
# notifications: written by the TV for one phone, kept by the relay until their hour
def relay_says(phone, what, name):
    phone.line.send(json.dumps(what))
    end = time.time() + 6
    while time.time() < end:
        if not phone.line.ready(1): continue
        msg = json.loads(phone.line.read() or 'null') or {}
        if name in msg: return msg[name]
got = relay_says(p, {'ask': 'voice'}, 'voice')
check('the relay has a key pair for Apple and Google', len(got) == 87 and got == relay_says(p, {'ask': 'voice'}, 'voice'))
tv('news 3600')
def coming(phone):
    return relay_says(phone, {'ask': 'news'}, 'news')
check('what is coming is on the relay', until(lambda: len(coming(p)) == 2, 8))
first = coming(p)[0]
note = seal.open_(keys, 'news', first[1])
check('sealed for this phone', note and note[1]['t'] == 'Salt Road' and first[0] == note[1]['at'] * 1000)
check('and for no other', seal.open_(keys2, 'news', first[1]) is None and 'Salt' not in json.dumps(first))
for to in ('https://evil.test/x', 'http://web.push.apple.com/x', 'https://127.0.0.1/'):
    k = 'B' + 'A' * 86
    check('no notification to ' + to, relay_says(p, {'push': {'to': to, 'p': k, 'a': 'A' * 22, 'm': '1.x'}}, 'push') == 400)
tv('news 2'); time.sleep(4)
check('its hour passed with no address: nothing breaks', p.ask({'c': 'tracks'})['ok'] == 1)
tv('drop'); check('the line comes back by itself', until(lambda: not did()['line'], 3) and until(lambda: did()['line'], 8))
r = Phone(room, one, keys); check('and works', r.ask({'c': 'pause'})['ok'] == 1)
sys.exit(1 if bad else 0)
