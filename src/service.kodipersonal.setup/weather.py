# -*- coding: utf-8 -*-
# Lune: the temperature at the top of the screen, and Kodi's weather page.
#
# Kodi runs this every half hour while the temperature is on screen. It used to be
# the Open-Meteo add-on, with a service of its own running all the time. The numbers
# still come from open-meteo.com (free, no account).
#
# Where you are: what that add-on had found, else what the relay sees of your
# internet address (the nearest town; nothing is kept there). Rounded to about ten
# kilometres, and kept here for a month:
#   <profile>/weather.json {"lat", "lon", "name", "found", "t", "answer"}
import json
import os
import re
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import xbmc
import xbmcgui
import xbmcvfs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resources.lib import files as disk

ASK = 'https://api.open-meteo.com/v1/forecast?'
OLD = 'special://profile/addon_data/weather.openmeteo/settings.xml'
FILE = 'special://profile/addon_data/service.kodipersonal.setup/weather.json'
FRESH, MOVED = 20 * 60, 30 * 86400
DAYS = 7
# WMO code: (words, Kodi's picture by day, by night)
SKY = {0: ('Clear', 32, 31), 1: ('Mostly clear', 34, 33), 2: ('Partly cloudy', 30, 29), 3: ('Cloudy', 26, 26),
       45: ('Fog', 20, 20), 48: ('Freezing fog', 20, 20), 51: ('Light drizzle', 9, 9), 53: ('Drizzle', 9, 9), 55: ('Heavy drizzle', 9, 9),
       56: ('Freezing drizzle', 8, 8), 57: ('Freezing drizzle', 8, 8), 61: ('Light rain', 11, 11), 63: ('Rain', 12, 12), 65: ('Heavy rain', 40, 40),
       66: ('Freezing rain', 10, 10), 67: ('Freezing rain', 10, 10), 71: ('Light snow', 14, 14), 73: ('Snow', 16, 16), 75: ('Heavy snow', 41, 41),
       77: ('Snow grains', 13, 13), 80: ('Showers', 39, 45), 81: ('Showers', 39, 45), 82: ('Heavy showers', 40, 47), 85: ('Snow showers', 46, 46),
       86: ('Snow showers', 46, 46), 95: ('Thunderstorm', 4, 47), 96: ('Thunderstorm, hail', 17, 17), 99: ('Thunderstorm, hail', 17, 17)}
WINDS = ('N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW')


def log(text, level=xbmc.LOGINFO):
    xbmc.log('[KODIPERSONAL] Weather: ' + text, level)


def get(url, patience=10):
    with urlopen(Request(url, headers={'User-Agent': 'Lune for Kodi'}), timeout=patience) as answer:
        return json.loads(answer.read(512 * 1024).decode('utf-8'))


def load():
    try:
        with open(xbmcvfs.translatePath(FILE), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def before():
    """What the Open-Meteo add-on knew, or None."""
    try:
        with open(xbmcvfs.translatePath(OLD), 'r', encoding='utf-8') as fh:
            known = dict(re.findall(r'<setting id="loc1([a-z]*)"[^>]*>([^<]+)</setting>', fh.read()))
        lat, lon = float(known['lat']), float(known['lon'])
    except (OSError, ValueError, KeyError):
        return None
    return {'lat': lat, 'lon': lon, 'name': known.get('') or known.get('name') or ''} if lat or lon else None


def seen():
    """The town the relay sees, or None."""
    from resources.lib import phone
    try:
        found = get(phone.address() + '/where')
        return {'lat': float(found['lat']), 'lon': float(found['lon']), 'name': str(found.get('city') or '')}
    except Exception as exc:
        log('no place found ({!r}).'.format(exc))
        return None


def place(data):
    """{"lat", "lon", "name"}: kept, or found again once a month."""
    had = isinstance(data.get('lat'), float) and isinstance(data.get('lon'), float)
    if had and 0 <= time.time() - disk.number(data.get('found')) < MOVED:
        return True
    found = (None if had else before()) or seen()
    if not found:
        return had
    data.update(lat=round(found['lat'], 1), lon=round(found['lon'], 1), name=found['name'], found=int(time.time()))
    data.pop('t', None)
    return True


def sky(code, day=True):
    words, light, dark = SKY.get(code, ('', 44, 44))
    return words, str(light if day else dark)


def number(value):
    return '' if value is None else str(int(round(value)))


def clock(text):
    return str(text or '')[11:16]


def words(answer, name):
    """Kodi's names for what Open-Meteo says."""
    now, daily, hourly = answer['current'], answer['daily'], answer['hourly']
    text, picture = sky(now.get('weather_code'), now.get('is_day', 1))
    out = {'Current.Location': name, 'Current.Condition': text, 'Current.FanartCode': picture, 'Current.OutlookIcon': picture + '.png',
           'Current.Temperature': number(now.get('temperature_2m')), 'Current.FeelsLike': number(now.get('apparent_temperature')),
           'Current.Humidity': number(now.get('relative_humidity_2m')), 'Current.Wind': number(now.get('wind_speed_10m')),
           'Current.WindDirection': WINDS[int(((now.get('wind_direction_10m') or 0) % 360) / 22.5 + .5) % 16], 'Current.DewPoint': '',
           'Current.UVIndex': number((daily.get('uv_index_max') or [None])[0]),
           'Current.ChancePrecipitation': number((daily.get('precipitation_probability_max') or [None])[0]),
           'Today.Sunrise': clock(daily['sunrise'][0]), 'Today.Sunset': clock(daily['sunset'][0])}
    for n, day in enumerate(daily['time'][:DAYS]):
        text, picture = sky(daily['weather_code'][n])
        long = time.strftime('%A', time.strptime(day, '%Y-%m-%d'))
        high, low = number(daily['temperature_2m_max'][n]), number(daily['temperature_2m_min'][n])
        out.update({'Day{}.{}'.format(n, k): v for k, v in (('Title', long), ('HighTemp', high), ('LowTemp', low), ('Outlook', text),
                                                          ('OutlookIcon', picture + '.png'), ('FanartCode', picture))})
        out.update({'Daily.{}.{}'.format(n + 1, k): v for k, v in (('LongDay', long), ('ShortDay', long[:3]), ('HighTemperature', high),
                                                                  ('LowTemperature', low), ('Outlook', text), ('OutlookIcon', picture + '.png'),
                                                                  ('FanartCode', picture))})
    start = next((n for n, at in enumerate(hourly['time']) if at >= str(now.get('time') or '')[:13]), 0)
    for n, at in enumerate(range(start, min(start + 24, len(hourly['time']))), 1):
        text, picture = sky(hourly['weather_code'][at], (hourly.get('is_day') or {}) and hourly['is_day'][at])
        out.update({'Hourly.{}.{}'.format(n, k): v for k, v in (('Time', clock(hourly['time'][at])), ('Temperature', number(hourly['temperature_2m'][at])),
                                                               ('Outlook', text), ('OutlookIcon', picture + '.png'), ('FanartCode', picture))})
    return out


def run():
    data = load()
    window = xbmcgui.Window(12600)
    if not place(data):
        window.clearProperty('Weather.IsFetched')
        return
    if not (isinstance(data.get('answer'), dict) and 0 <= time.time() - disk.number(data.get('t')) < FRESH):
        try:
            data['answer'] = get(ASK + urlencode({
                'latitude': data['lat'], 'longitude': data['lon'], 'timezone': 'auto', 'forecast_days': DAYS,
                'current': 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m,wind_direction_10m',
                'hourly': 'temperature_2m,weather_code,is_day',
                'daily': 'weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,precipitation_probability_max'}))
            data['t'] = int(time.time())
        except Exception as exc:
            log('no answer ({!r}).'.format(exc), xbmc.LOGWARNING)
        path = xbmcvfs.translatePath(FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        disk.write(path, json.dumps(data))
    # Older than half a day says nothing about now.
    if not isinstance(data.get('answer'), dict) or not 0 <= time.time() - disk.number(data.get('t')) < 12 * 3600:
        for name in ('Current.Temperature', 'Current.Condition', 'Weather.IsFetched'):
            window.clearProperty(name)
        return
    for name, value in words(data['answer'], data.get('name') or 'Here').items():
        window.setProperty(name, value)
    for name, value in (('Locations', '1'), ('Location1', data.get('name') or 'Here'), ('WeatherProvider', 'Open-Meteo.com'),
                        ('Forecast.IsFetched', 'true'), ('Current.IsFetched', 'true'), ('Daily.IsFetched', 'true'),
                        ('Hourly.IsFetched', 'true'), ('Today.IsFetched', 'true'), ('Weather.IsFetched', 'true')):
        window.setProperty(name, value)


if __name__ == '__main__':
    run()
