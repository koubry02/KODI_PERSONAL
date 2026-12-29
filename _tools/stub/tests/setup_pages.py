"""The setup: every step has a page that can be drawn, and the Stremio add-ons
switch where they are (resources/lib/setup_wizard.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
from resources.lib import setup_wizard as s, ui  # noqa: E402

ICONS = os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup', 'resources', 'skins', 'Default', 'media')
log = lambda *a: None       # noqa: E731


class Phones(object):
    data = {'phones': {}}


seen = []
ui.guide = lambda title, lines, buttons, **k: seen.append((title, lines, buttons, k)) or 0
for cls in s.STEPS:
    step = cls(log)
    step.phones = Phones()
    if cls is s.YouTubeStep:
        step._keys_set = lambda: True
    assert step.ask() is True, cls
    title, lines, buttons, k = seen[-1]
    assert title and 0 < len(lines) <= 5 and all(lines) and '{typed}' not in ''.join(lines), title
    assert os.path.exists(os.path.join(ICONS, k['icon'])), k['icon']
    assert k['text'] and len(buttons[0]) < 24
    assert '\u2014' not in ''.join(lines) + k['text']
assert [c.need for c in s.STEPS if c.key in ('livetv', 'youtube')] == [s.OPTIONAL] * 2

asked = []


class Stremio(s.StremioStep):
    now = [{'key': k, 'name': k, 'about': '', 'on': k == 'a'} for k in 'abc']

    def _ask(self, on=None):
        if on is not None:
            asked.append(on)
            self.now = [dict(a, on=not on or a['key'] in on) for a in self.now]
        return self.now


def select(title, rows, stay=None, **k):
    assert [r['value'] for r in rows[1:4]] == ['On', 'Off', 'Off']
    assert stay(1)[1]['value'] == 'On' and not asked            # the last one stays on
    assert [r['value'] for r in stay(2)[1:4]] == ['On', 'On', 'Off'] and asked[-1] == ['a', 'b']
    assert [r['value'] for r in stay(3)[1:4]] == ['On'] * 3 and asked[-1] == []
    assert [r['value'] for r in stay(1)[1:4]] == ['Off', 'On', 'On'] and asked[-1] == ['b', 'c']
    assert [r['value'] for r in stay(0)[1:4]] == ['On'] * 3 and asked[-1] == []
    assert stay(4) is None
    return -1


ui.select = select
Stremio(log).page()
print('setup_pages: ok')
