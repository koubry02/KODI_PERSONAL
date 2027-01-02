"""The edits to other add-ons (service.py, BRANDING_TEXT) are applied at every start,
so an edit must not hold the text it looks for: it would go in again every time
(1.0.78).  Run: python3 _tools/stub/tests/edits.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = open(os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup', 'service.py'), encoding='utf-8').read()
part = SOURCE[SOURCE.index('BRANDING_TEXT = ('):SOURCE.index('BRANDING_IMAGES = (')]
names = {'os': os}
while True:
    try:
        exec(part, names)
        break
    except NameError as error:
        names[str(error).split("'")[1]] = '?'

count, wrong = 0, []
for _addon, swaps in names['BRANDING_TEXT']:
    for path, old, new in swaps:
        count += 1
        if not old or old in new:
            wrong.append('{}: {!r}'.format(path, old[:90]))
print('\n'.join(wrong) or 'all fine')
print('{} edits'.format(count))
sys.exit(bool(wrong))
