"""The weather: where you are, what it is like, and a bad day for the internet."""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
import xbmcvfs  # noqa: E402
ROOM = tempfile.mkdtemp()
xbmcvfs.translatePath = lambda p: os.path.join(ROOM, p.replace('special://', ''))
import xbmcgui  # noqa: E402
import weather  # noqa: E402

bad, asked = [], []


def check(name, got, wanted=True):
    print('ok' if got == wanted else 'WRONG', name, '' if got == wanted else '{!r} is not {!r}'.format(got, wanted))
    if got != wanted:
        bad.append(name)


DAYS = [time.strftime('%Y-%m-%d', time.localtime(time.time() + n * 86400)) for n in range(7)]
HOURS = ['{}T{:02d}:00'.format(d, h) for d in DAYS for h in range(24)]
ANSWER = {'current': {'time': DAYS[0] + 'T14:15', 'temperature_2m': 17.6, 'relative_humidity_2m': 61, 'apparent_temperature': -0.4, 'is_day': 0,
                      'weather_code': 2, 'wind_speed_10m': 11.2, 'wind_direction_10m': 355},
          'hourly': {'time': HOURS, 'temperature_2m': [n % 24 for n in range(168)], 'weather_code': [0] * 168, 'is_day': [1] * 168},
          'daily': {'time': DAYS, 'weather_code': [3, 61, 95, 0, 999, 45, 71], 'temperature_2m_max': [20.4, None, 18, 18, 18, 18, 18],
                    'temperature_2m_min': [9.5] * 7, 'sunrise': [d + 'T08:31' for d in DAYS], 'sunset': [d + 'T18:34' for d in DAYS],
                    'uv_index_max': [3.2] * 7, 'precipitation_probability_max': [None] * 7}}
state = {'down': False, 'where': {'city': 'Mohammedia', 'lat': '33.6835', 'lon': '-7.3849'}}


def get(url, patience=10):
    asked.append(url)
    if state['down']:
        raise OSError('no internet')
    return json.loads(json.dumps(state['where'] if url.endswith('/where') else ANSWER))


weather.get = get
window = xbmcgui.Window(12600)
say = window.getProperty
weather.run()
check('the town, and roughly where', ('latitude=33.7&longitude=-7.4' in asked[-1], say('Location1')), (True, 'Mohammedia'))
check('now', (say('Current.Temperature'), say('Current.FeelsLike'), say('Current.Condition'), say('Current.FanartCode'), say('Current.WindDirection')),
      ('18', '0', 'Partly cloudy', '29', 'N'))
check('a day, and one without a number', (say('Day0.HighTemp'), say('Day1.HighTemp'), say('Day4.Outlook'), say('Daily.1.Outlook')), ('20', '', '', 'Cloudy'))
check('the hours start now', (say('Hourly.1.Time'), say('Hourly.24.Time')), ('14:00', '13:00'))
n = len(asked)
weather.run()
check('asked again at once: from the disk', len(asked), n)
state['down'] = True
data = weather.load()
data['t'] -= 3600
json.dump(data, open(weather.xbmcvfs.translatePath(weather.FILE), 'w'))
weather.run()
check('no internet: what it was an hour ago', say('Current.Temperature'), '18')
data['t'] -= 13 * 3600
json.dump(data, open(weather.xbmcvfs.translatePath(weather.FILE), 'w'))
weather.run()
check('and nothing once that says nothing any more', say('Current.Temperature'), '')
os.remove(weather.xbmcvfs.translatePath(weather.FILE))
weather.run()
check('no place, no internet: no fault', say('Weather.IsFetched'), '')
state['down'] = False
old = weather.xbmcvfs.translatePath(weather.OLD)
os.makedirs(os.path.dirname(old))
open(old, 'w').write('<settings><setting id="loc1">Rabat</setting><setting id="loc1lat">34.02</setting><setting id="loc1lon">-6.83</setting></settings>')
weather.run()
check('the place the other add-on had', (say('Location1'), 'latitude=34.0&' in asked[-1]), ('Rabat', True))
for junk in ('', '[]', '{"lat": "x", "answer": 3}', '{"lat": 1.0, "lon": 2.0, "found": null, "answer": {"current": {}}, "t": "q"}'):
    open(weather.xbmcvfs.translatePath(weather.FILE), 'w').write(junk)
    weather.run()
check('a broken file: asked again', say('Current.Temperature'), '18')
print('all fine' if not bad else '{} wrong'.format(len(bad)))
sys.exit(1 if bad else 0)
