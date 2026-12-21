"""Read Mako's own notification buffers; never keep a separate message archive."""
import fcntl
import json
from pathlib import Path
import tempfile
from html.parser import HTMLParser
from gi.repository import Gio, GLib
import notifications


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[]
    def handle_data(self,data):self.parts.append(data)
    def handle_starttag(self,tag,attrs):
        if tag in ('br','p'):self.parts.append('\n')


def plain(value,limit):
    parser=PlainText();parser.feed(str(value or '')[:limit*2]);parser.close()
    return ''.join(parser.parts).strip()[:limit]


def normalize(current,history):
    rows={}
    for source,active in ((history,False),(current,True)):
        if not isinstance(source,list):raise ValueError('Unsupported Mako notification list')
        for item in source:
            if not isinstance(item,dict) or not isinstance(item.get('id'),int) or item['id']<0:continue
            rows[item['id']]={'id':item['id'],'app':plain(item.get('app_name'),80) or 'Notification',
                'summary':plain(item.get('summary'),180),'body':plain(item.get('body'),1200),'active':active,
                'open':active and isinstance(item.get('actions'),dict) and 'default' in item['actions']}
    return sorted(rows.values(),key=lambda row:row['id'],reverse=True)[:30]


def grouped(rows, query='', active_only=False):
    """Keep the newest matching app first and preserve order within each group."""
    needle = query.strip().casefold()
    groups = {}
    for row in rows:
        if active_only and not row['active']:
            continue
        if needle and not any(needle in row[key].casefold() for key in ('app', 'summary', 'body')):
            continue
        groups.setdefault(row['app'], []).append(row)
    return groups


def owner():
    # IDs are reused when Mako restarts, including within the same login.
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    name = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                         'org.freedesktop.DBus', 'GetNameOwner',
                         GLib.Variant('(s)', ('org.freedesktop.Notifications',)),
                         None, Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]
    return f'{bus.get_guid()}:{name}'


def state_file():
    return Path(GLib.get_user_runtime_dir()) / 'minimal-hyprland' / 'hidden-notifications.json'


def hidden(service):
    try:
        data = json.loads(state_file().read_text())
    except (FileNotFoundError, ValueError):
        return set()
    if not isinstance(data, dict) or data.get('owner') != service or not isinstance(data.get('ids'), list):
        return set()
    return {i for i in data['ids'] if type(i) is int}


def buffers():
    def read(command):
        items = json.loads(notifications.mako(command, '-j'))
        if not isinstance(items, list):
            raise ValueError('Unsupported Mako notification list')
        return {r['id']: r for r in items if isinstance(r, dict) and type(r.get('id')) is int and r['id'] > 0}
    return read('list'), read('history')


def snapshot():
    service = owner()
    current, recent = buffers()
    # Filter before the display limit, including custom Mako history sizes.
    for ident in hidden(service):
        recent.pop(ident, None)
    modes = notifications.mako('mode').splitlines()
    return {'rows': normalize(list(current.values()), list(recent.values())),
            'owner': service, 'ids': current.keys() | recent.keys(), 'active_ids': set(current),
            'paused': notifications.MODE in modes, 'focus': notifications.FOCUS in modes}


def remove(service, ids):
    """Dismiss only the selected snapshot, never a later incoming notification."""
    path = state_file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if service != owner():
            return
        current, recent = buffers()
        for ident in current.keys() & ids:
            notifications.mako('dismiss', '-h', '-n', str(ident))
        # Mako cannot erase individual expired entries. Remember IDs only,
        # pruning old ones and covering the race where a live item just expired.
        ignored = (hidden(service) | ids) & (recent.keys() | current.keys())
        with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as stream:
            json.dump({'owner': service, 'ids': sorted(ignored)}, stream)
        Path(stream.name).replace(path)


def action(name,ident=None):
    if name=='dnd':notifications.mako('mode','-t',notifications.MODE);notifications.refresh_bars()
    elif name == 'remove': remove(*ident)
    elif name in ('dismiss','open'):
        if not isinstance(ident,int) or ident<0:raise ValueError('Invalid notification ID')
        args=('dismiss','-n',str(ident)) if name=='dismiss' else ('invoke','-n',str(ident),'default')
        notifications.mako(*args)
    else:raise ValueError('Unknown notification action')
