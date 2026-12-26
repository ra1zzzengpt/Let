"""Vibe-only MPRIS reader, Spotify artwork and timed text. No audio downloads."""
from bisect import bisect_right
import http.client
import io
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlencode

import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, Gio, GLib
from PIL import Image

from media_player import select_player
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hypr/material'))
import widget_music

PLAYER = 'org.mpris.MediaPlayer2.Player'
ART = re.compile(r'https?://(?:i\.scdn\.co|open\.spotify\.com)/image/([a-fA-F0-9]{40})(?:\?.*)?')
TRACK = re.compile(r'(?:spotify:track:|/com/spotify/track/|https://open\.spotify\.com/(?:intl-[\w-]+/)?track/)([a-zA-Z0-9]{22})(?:[?#].*)?')
STAMP = re.compile(r'\[(\d{1,3}):([0-5]\d(?:[.:]\d{1,3})?)\]')


def sample():
    """Read position and metadata together; never activate a dormant player."""
    flags = Gio.DBusCallFlags.NO_AUTO_START
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        names, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                               'ListNames', None, None, flags, 700, None).unpack()
    except GLib.Error:
        return {}
    players = []
    for name in names:
        if not name.startswith('org.mpris.MediaPlayer2.'):
            continue
        try:
            props, = bus.call_sync(name, '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties',
                                   'GetAll', GLib.Variant('(s)', (PLAYER,)), None, flags, 500, None).unpack()
            meta = props.get('Metadata') or {}
            artists = meta.get('xesam:artist') or ''
            if isinstance(artists, list):
                artists = ', '.join(artists)
            players.append(dict(instance=name, status=props['PlaybackStatus'].lower(),
                                stamp=time.monotonic(), position=widget_music.seconds(str(props.get('Position'))),
                                length=widget_music.seconds(str(meta.get('mpris:length'))),
                                title=' '.join(str(meta.get('xesam:title') or '').split())[:300],
                                artist=' '.join(artists.split())[:300], album=str(meta.get('xesam:album') or '')[:300],
                                trackid=str(meta.get('mpris:trackid') or ''), url=str(meta.get('xesam:url') or ''),
                                art=str(meta.get('mpris:artUrl') or ''), text=str(meta.get('xesam:asText') or '')[:64000]))
        except (GLib.Error, KeyError, TypeError, ValueError, AttributeError):
            continue
    return select_player(players) or {}


def request(host, path, limit=512 * 1024):
    # Fixed services, no redirects. Never send a player-supplied URL or credentials
    # to a third party, including when Spotify responds with a thumbnail link.
    headers = {'User-Agent': 'Let-Vibe/1.0 (Homelet desktop)'}
    if host == 'api.spotify.com':
        headers['Authorization'] = 'Bearer ' + os.environ['HOMELET_SPOTIFY_TOKEN']
    conn = http.client.HTTPSConnection(host, timeout=4)
    try:
        conn.request('GET', path, headers=headers)
        with conn.getresponse() as response:
            if response.status == 200:
                data = response.read(limit + 1)
                if len(data) <= limit:
                    return data
    except (OSError, ValueError, http.client.HTTPException):
        pass
    finally:
        conn.close()
    return b''


def metadata(host, path, **params):
    try:
        return json.loads(request(host, path + '?' + urlencode(params)))
    except (ValueError, RecursionError):
        return None


def spotify_image(track):
    direct = ART.fullmatch(track.get('art', ''))
    if direct:
        return direct[1]
    ident = TRACK.fullmatch(track.get('url', '')) or TRACK.fullmatch(track.get('trackid', ''))
    if ident:
        info = metadata('open.spotify.com', '/oembed', url='https://open.spotify.com/track/' + ident[1])
        if isinstance(info, dict):
            thumb = ART.fullmatch(str(info.get('thumbnail_url')))
            if thumb:
                return thumb[1]
    # Spotify's official title/artist search requires an access token; native
    # Spotify playback above does not. Don't guess artwork for unrelated titles.
    if track.get('title') and track.get('artist') and os.getenv('HOMELET_SPOTIFY_TOKEN'):
        info = metadata('api.spotify.com', '/v1/search', type='track', limit=5,
                        q=f'track:{track["title"]} artist:{track["artist"].split(", ")[0]}')
        try:
            for item in info['tracks']['items']:
                if item['name'].casefold() != track['title'].casefold():
                    continue
                if item['artists'][0]['name'].casefold() != track['artist'].split(', ')[0].casefold():
                    continue
                thumb = ART.fullmatch(item['album']['images'][0]['url'])
                if thumb:
                    return thumb[1]
        except (KeyError, IndexError, TypeError, AttributeError):
            pass
    return None


def cover(track):
    if not os.getenv('HOMELET_VIBE_OFFLINE'):
        image = spotify_image(track)
        if image:
            data = request('i.scdn.co', '/image/' + image, 4 * 1024 * 1024)
            try:
                with Image.open(io.BytesIO(data), formats=['JPEG', 'PNG', 'WEBP']) as pic:
                    if pic.width * pic.height <= 16_000_000:
                        pic.thumbnail((1280, 1280))
                        rgb = pic.convert('RGB')
                        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(rgb.tobytes()),
                            GdkPixbuf.Colorspace.RGB, False, 8, rgb.width, rgb.height, rgb.width * 3)
            except (OSError, ValueError, Image.DecompressionBombError):
                pass
    return widget_music.cover(track.get('art', ''))


class Lyrics:
    def __init__(self, text=''):
        offset = re.search(r'\[offset:([+-]?\d{1,7})\]', text, re.I)
        advance = int(offset[1]) / 1000 if offset else 0.
        timed = []
        for line in text[:64000].splitlines():
            words = STAMP.sub('', line).strip()[:500]
            for minutes, seconds in STAMP.findall(line):
                timed.append((int(minutes) * 60 + float(seconds.replace(':', '.')) - advance, words))
        timed.sort(key=lambda pair: pair[0])
        self.times = [stamp for stamp, _ in timed]
        self.lines = [line for _, line in timed] if timed else [line.strip()[:500] for line in text.splitlines() if line.strip()]

    def index(self, position):
        return bisect_right(self.times, position) - 1


CLEAN_TITLE = re.compile(r'\s*(?:\((?:feat\.?|ft\.?|with|remaster(?:ed)?|radio edit|explicit|clean)[^)]*\)|-\s*(?:remaster(?:ed)?|radio edit|single version|album version|explicit|clean).*)$', re.I)


def _norm_title(value):
    return CLEAN_TITLE.sub('', str(value or '')).strip().casefold()


def lyrics(track):
    embedded = Lyrics(track.get('text', ''))
    if embedded.times or os.getenv('HOMELET_VIBE_OFFLINE') or not track.get('title') or not track.get('artist'):
        return embedded
    # Match the recording, not just the song: a live or extended version can
    # have a very different timeline. Only artist/title go into the query.
    artist = track['artist'].split(', ')[0]
    raw_title = track['title'].casefold()
    clean_title = _norm_title(track['title'])
    hits = metadata('lrclib.net', '/api/search', artist_name=artist, track_name=track['title'])
    if not hits and clean_title and clean_title != raw_title:
        hits = metadata('lrclib.net', '/api/search', artist_name=artist, track_name=clean_title)
    best, score = embedded, None
    for hit in hits if isinstance(hits, list) else []:
        if not isinstance(hit, dict):
            continue
        hit_title = str(hit.get('trackName') or '').casefold()
        exact = hit_title == raw_title
        if not exact and (not clean_title or _norm_title(hit_title) != clean_title):
            continue
        if artist.casefold() not in str(hit.get('artistName')).casefold():
            continue
        duration = hit.get('duration')
        delta = 0
        if track.get('length') and isinstance(duration, (int, float)):
            delta = abs(duration - track['length'])
            if delta > 4:
                continue
        text = hit.get('syncedLyrics') or hit.get('plainLyrics')
        if not isinstance(text, str) or not text.strip():
            continue
        result = Lyrics(text[:64000])
        rank = (not result.times, not exact, hit.get('albumName') != track.get('album'), delta)
        if score is None or rank < score:
            best, score = result, rank
    return best
