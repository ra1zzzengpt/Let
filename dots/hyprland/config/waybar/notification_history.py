"""Read Mako's own notification buffers; never keep a separate message archive."""
import json
from html.parser import HTMLParser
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


def snapshot():
    current=json.loads(notifications.mako('list','-j'))
    history=json.loads(notifications.mako('history','-j'))
    modes = notifications.mako('mode').splitlines()
    return {'rows': normalize(current, history), 'paused': notifications.MODE in modes,
            'focus': notifications.FOCUS in modes, 'active_count': len(current)}


def action(name,ident=None):
    if name=='dnd':notifications.mako('mode','-t',notifications.MODE);notifications.refresh_bars()
    elif name=='dismiss_all':notifications.mako('dismiss','-a')
    elif name in ('dismiss','open'):
        if not isinstance(ident,int) or ident<0:raise ValueError('Invalid notification ID')
        args=('dismiss','-n',str(ident)) if name=='dismiss' else ('invoke','-n',str(ident),'default')
        notifications.mako(*args)
    else:raise ValueError('Unknown notification action')
