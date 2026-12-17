"""Validated, normalized desktop layouts; separate from shipped configuration."""
import json
import math
import os
from pathlib import Path
import tempfile
import uuid

STATE = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/widgets.json'
SPECS = {
    'app_activity': ('App activity',340,265),
    'github_activity': ('GitHub activity & commits',560,460), 'github_streak': ('GitHub streak',280,200),
    'server': ('Server overview',320,225), 'server_network': ('Server traffic',300,170),
    'server_containers': ('Containers',340,225), 'calendar': ('Calendar',285,280),
    'music_player': ('Music Player',408,174),
    'gpu_temperature': ('GPU Temperature',270,184),
    'analog_clock': ('Analog Clock',256,256),
    'system_uptime': ('System Uptime',340,156),
    'network_graph': ('Network Graph',360,200),
    'network': ('Network traffic',320,210), 'uptime': ('Uptime',280,150),
    'weather': ('Weather',300,190), 'clock': ('Bubble clock',260,300),
    'visualizer': ('Equalizer',360,170), 'cpu': ('CPU',280,170),
    'gpu': ('GPU',300,170), 'memory': ('Memory',280,170),
    'disk': ('Storage',280,170), 'battery': ('Battery',240,150),
    'sparkles': ('Sparkles',180,180), 'bloom': ('Bloom',180,180),
    'orbit': ('Orbit',180,180), 'clover': ('Clover',180,180),
    'ribbon': ('Ribbon',180,180), 'constellation': ('Constellation',220,180),
    'comet': ('Comet',180,180), 'pinwheel': ('Pinwheel',180,180), 'ripple': ('Ripple',180,180),
    'cookie4': ('Cookie 4',180,180), 'cookie6': ('Cookie 6',180,180),
    'cookie7': ('Cookie 7',180,180), 'cookie9': ('Cookie 9',180,180),
    'cookie12': ('Cookie 12',180,180), 'puffy': ('Puffy',180,180),
    'sunny': ('Sunny',180,180),
    'diamond': ('Diamond',180,180), 'soft_diamond': ('Soft diamond',180,180),
    'hexagon': ('Hexagon',180,180), 'triangle': ('Triangle',180,180),
    'arch': ('Arch',180,180), 'burst': ('Starburst',180,180), 'heart': ('Heart',180,180),
}
# Preserve saved IDs while presenting the canonical Material names.
for _kind, _shape in json.loads(Path(__file__).with_name('pixel_shapes.json').read_text()).items():
    SPECS[_kind]=(_shape['name'],180,180)

LOCK_SPECS={'password': ('Password',320,60), 'date': ('Date',320,36),
            'user': ('User / keyboard layout',320,32), 'hint': ('Unlock hint',320,30)}
ALL_SPECS={**SPECS,**LOCK_SPECS}
KINDS = tuple(ALL_SPECS)
MIN_SCALE, MAX_SCALE = .7, 2.0


def fit(item,screen):
    """Keep old normalized positions, but constrain pixel aspect and readable scale."""
    item=dict(item);sw,sh=screen;_,bw,bh=ALL_SPECS[item['kind']]
    maximum=min(MAX_SCALE,sw/bw,sh/bh)
    scale=min(maximum,max(min(MIN_SCALE,maximum),item['w']*sw/bw))
    item['w'],item['h']=bw*scale/sw,bh*scale/sh
    item['x']=max(0,min(1-item['w'],item['x']))
    item['y']=max(0,min(1-item['h'],item['y']))
    return item


def resize(item,screen,dx,dy):
    """Project a diagonal drag onto a single scale; never stretch axes independently."""
    item=fit(item,screen);sw,sh=screen;_,bw,bh=ALL_SPECS[item['kind']]
    scale=item['w']*sw/bw+(dx*bw+dy*bh)/(bw*bw+bh*bh)
    maximum=min(MAX_SCALE,(1-item['x'])*sw/bw,(1-item['y'])*sh/bh)
    scale=max(min(MIN_SCALE,maximum),min(maximum,scale))
    item['w'],item['h']=bw*scale/sw,bh*scale/sh
    return item


def normalize(item):
    if not isinstance(item,dict) or item.get('kind') not in KINDS: return None
    try:
        x,y,w,h=(float(item.get(k,v)) for k,v in zip(('x','y','w','h'),(.1,.15,.2,.25)))
        rotation=float(item.get('rotation',0))
        if not all(math.isfinite(v) for v in (x,y,w,h,rotation)):return None
    except (ValueError,TypeError):return None
    w=max(.02,min(.95,w));h=max(.02,min(.9,h))
    return {'id':str(item.get('id') or uuid.uuid4().hex),'kind':item['kind'],
            'x':max(0,min(1-w,x)),'y':max(0,min(1-h,y)),'w':w,'h':h,
            'animated':item.get('animated', item['kind'] not in {'diamond','soft_diamond','hexagon','triangle','arch','burst','heart'}) is True,
            'rotation':round(rotation%360,1)}


def load(path=None):
    path=path or STATE
    try:
        raw=json.loads(path.read_text())
        if not isinstance(raw,dict) or not isinstance(raw.get('monitors'),dict):return {}
        return {name:[clean for item in items[:32] if (clean:=normalize(item))]
                for name,items in raw['monitors'].items() if isinstance(name,str) and isinstance(items,list)}
    except (OSError,ValueError):return {}


def save_monitor(name,items,path=None):
    path=path or STATE
    data=load(path);data[name]=[clean for item in items[:32] if (clean:=normalize(item))]
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix='.widgets-')
    try:
        with os.fdopen(fd,'w') as f:json.dump({'version':1,'monitors':data},f,indent=2)
        os.replace(temp,path)
    finally:Path(temp).unlink(missing_ok=True)
