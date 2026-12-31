"""Web Mercator geometry and worker-only OpenStreetMap services for Let Maps."""
from dataclasses import dataclass
from http.client import HTTPException
import io
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image, ImageChops, ImageOps

TILE = 256
MAX_ZOOM = 19
MAX_LAT = math.degrees(math.atan(math.sinh(math.pi)))
AGENT = 'LetMaps/1.0 (+https://github.com/ra1zzzengpt/Homelet)'
NETWORK_ERRORS = (OSError, HTTPException, ValueError, OverflowError, Image.DecompressionBombError)
CACHE = Path(os.getenv('XDG_CACHE_HOME') or Path.home()/'.cache')/'homelet/maps'


def project(lat, lon):
    """Normalized world coordinates, independent of zoom."""
    lat = min(MAX_LAT, max(-MAX_LAT, lat))
    y = (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2
    return (lon+180)/360, min(1, max(0, y))


def unproject(x, y):
    return math.degrees(math.atan(math.sinh(math.pi*(1-2*y)))), (x % 1)*360-180


def wrapped(dx):
    return (dx+.5) % 1 - .5


class View:
    def __init__(self):
        self.width = self.height = 1
        self.world()

    def world(self):
        self.x, self.y = project(25, 0)
        self.zoom = 2

    @property
    def size(self):
        return TILE << self.zoom

    def point(self, x, y):
        return self.x+(x-self.width/2)/self.size, self.y+(y-self.height/2)/self.size

    def pan(self, dx, dy):
        self.x = (self.x-dx/self.size) % 1
        self.y = max(0, min(1, self.y-dy/self.size))

    def scale(self, delta, x, y):
        anchor = self.point(x, y)
        self.zoom = max(1, min(MAX_ZOOM, self.zoom+delta))
        after = self.point(x, y)
        self.pan((after[0]-anchor[0])*self.size, (after[1]-anchor[1])*self.size)

    def fit(self, points, max_zoom=17, center=None):
        # Unwrap near the first point, so routes can cross the date line.
        first = points[0][0]
        xs = [first+wrapped(x-first) for x, _ in points]
        ys = [y for _, y in points]
        self.x, self.y = center or (((min(xs)+max(xs))/2) % 1, (min(ys)+max(ys))/2)
        dx = max(abs(wrapped(x-self.x)) for x in xs)
        dy = max(abs(y-self.y) for y in ys)
        self.zoom = max_zoom
        while self.zoom > 1 and (2*dx*self.size > self.width-100 or 2*dy*self.size > self.height-100):
            self.zoom -= 1

    def tiles(self):
        """Only visible tiles. Longitude repeats; latitude never wraps."""
        n = 1 << self.zoom
        left, top = (round(v*self.size) for v in self.point(0, 0))
        for row in range(max(0, top//TILE), min(n, (top+self.height-1)//TILE+1)):
            for col in range(left//TILE, (left+self.width-1)//TILE+1):
                yield (self.zoom, col % n, row), col*TILE-left, row*TILE-top


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    bounds: tuple = ()
    named: bool = True

    def __post_init__(self):
        if not (-MAX_LAT <= self.lat <= MAX_LAT and -180 <= self.lon <= 180):
            raise ValueError('Outside the map')

    @property
    def point(self):
        return project(self.lat, self.lon)

    @property
    def coords(self):
        return f'{self.lat:.5f}, {self.lon:.5f}'


def coordinates(query):
    number = r'([+-]?\d+(?:\.\d+)?)'
    match = re.fullmatch(number+r'(?:\s*,\s*|\s+)'+number, query.strip())
    if match:
        return Place('Coordinates', *map(float, match.groups()), named=False)


def request(url, limit):
    with urlopen(Request(url, headers={'User-Agent': AGENT}), timeout=8) as response:
        data = response.read(limit+1)
    if len(data) > limit:
        raise ValueError('Response too large')
    return data


# Explicit submissions only. Share the public service limits across reopened panels.
_last = {}
_lock = threading.Lock()


class RateLimited(ValueError):
    pass


def service(host, path):
    with _lock:
        now = time.monotonic()
        if now-_last.get(host, -math.inf) < 1.1:
            raise RateLimited
        _last[host] = now
    return json.loads(request('https://'+host+path, 2_000_000))


def display_name(row):
    name = ' '.join(row['display_name'].split())[:400]
    if not name or '\0' in name:
        raise ValueError('Invalid place name')
    return name


def address(place):
    params = urlencode(dict(lat=place.lat, lon=place.lon, format='jsonv2'))
    row = service('nominatim.openstreetmap.org', '/reverse?'+params)
    # Keep the actual pin, not the centre of the nearest building or street.
    return Place(display_name(row), place.lat, place.lon)


def search(query):
    params = urlencode(dict(q=query, format='jsonv2', limit=8))
    rows = service('nominatim.openstreetmap.org', '/search?'+params)
    if not isinstance(rows, list):
        raise ValueError('Invalid results')
    results = []
    for row in rows[:8]:
        try:
            name = display_name(row)
            bounds = ()
            if row.get('boundingbox'):
                south, north, west, east = map(float, row['boundingbox'])
                if -90 <= south <= north <= 90 and -180 <= west <= east <= 180:
                    bounds = (project(south, west), project(north, east))
            results.append(Place(name, float(row['lat']), float(row['lon']), bounds))
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            continue
    return results


@dataclass(frozen=True)
class Route:
    points: list
    distance: float
    seconds: float


def drive(start, end):
    pair = ';'.join(f'{place.lon:.6f},{place.lat:.6f}' for place in (start, end))
    data = service('router.project-osrm.org', '/route/v1/driving/'+pair+'?overview=simplified&geometries=geojson')
    row = data['routes'][0]
    coords = row['geometry']['coordinates']
    distance, seconds = float(row['distance']), float(row['duration'])
    if not 2 <= len(coords) <= 20000 or not (0 <= distance < 1e8 and 0 <= seconds < 1e8):
        raise ValueError('Invalid route')
    points = [Place('', float(lat), float(lon)).point for lon, lat in coords]
    return Route(points, distance, seconds)


def cached_tile(key, data=None):
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(CACHE/'tiles.sqlite3', timeout=2)
    try:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS tiles (id TEXT PRIMARY KEY, fetched REAL, png BLOB)')
            if data is None:
                return db.execute('SELECT fetched, png FROM tiles WHERE id=?', (key,)).fetchone()
            db.execute('INSERT OR REPLACE INTO tiles VALUES (?, ?, ?)', (key, time.time(), data))
            db.execute('DELETE FROM tiles WHERE rowid IN (SELECT rowid FROM tiles ORDER BY rowid DESC LIMIT -1 OFFSET 1024)')
    finally:
        db.close()


def decode(data):
    with Image.open(io.BytesIO(data), formats=['PNG']) as image:
        if image.size != (TILE, TILE):
            raise ValueError('Invalid tile')
        return image.convert('RGB')


def tile(key):
    path = '%d/%d/%d' % key
    stale = None
    try:
        row = cached_tile(path)
        if row:
            stale = decode(row[1])
            if time.time()-row[0] < 7*86400:
                return stale
    except (OSError, sqlite3.Error, ValueError, Image.DecompressionBombError):
        pass
    try:
        data = request('https://tile.openstreetmap.org/'+path+'.png', 512_000)
        image = decode(data)
    except NETWORK_ERRORS:
        if stale is not None:
            return stale
        raise
    try:
        cached_tile(path, data)
    except (OSError, sqlite3.Error):
        pass  # A full or read-only cache must not break online use.
    return image


def tile_pixels(key, colors):
    original = tile(key)
    # Keep labels bright, water dark and white roads distinct from off-white land.
    _, surface, _, accent, text, _ = colors
    # OSM uses warm colours for arterials, cooler ones for water and parks.
    red, green, blue = original.split()
    gray = original.convert('L').point([min(255, max(10, (195-i)*3, i-182)) for i in range(256)])
    roads = ImageChops.subtract(red, blue).point([min(130, max(0, (i-25)*3)) for i in range(256)])
    gray = ImageChops.lighter(gray, ImageChops.darker(roads, red))
    water = ImageChops.subtract(blue, red).point([min(28, i) for i in range(256)])
    gray = ImageChops.subtract(gray, ImageChops.darker(water, green))
    themed = ImageOps.colorize(gray, surface, text, mid=accent, midpoint=205)
    return tuple(image.tobytes() for image in (themed, original))
