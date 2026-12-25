"""Narrow runtime settings mutations; preserve module definitions and personal files."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

CONFIG=Path(os.getenv('XDG_CONFIG_HOME',Path.home()/'.config'))
STATE=Path(os.getenv('XDG_STATE_HOME',Path.home()/'.local/state'))/'homelet'
SECTIONS={'modules-left':'Left','modules-center':'Center','modules-right':'Right','group/workspaces':'Workspaces','group/date-weather':'Date & weather'}
LABELS={'custom/space':'Active space','tray':'System tray','group/workspaces':'Workspaces','custom/session':'Development session','group/date-weather':'Date & weather',
        'clock#date':'Date','clock#time':'Clock','custom/weather':'Weather','cpu':'CPU','memory':'Memory',
        'custom/vpn':'Mullvad VPN','network':'Network','bluetooth':'Bluetooth','custom/wireless-battery':'Wireless batteries','custom/mic-indicator':'Microphone indicator','pulseaudio#microphone':'Microphone','pulseaudio':'Volume','custom/equalizer':'Equalizer (legacy)','group/media':'Media player',
        'backlight':'Brightness','battery':'Battery',
        'hyprland/language':'Keyboard layout','custom/ssh':'Server','custom/github':'GitHub','custom/activity':'App activity','custom/keys':'Key Stats','cffi/let-motion':'Click animations','custom/recording':'Screen recording','custom/notifications':'Notifications','custom/power':'System panel','custom/settings':'Let Settings'}
DEFAULTS={'modules-left': ['custom/power', 'custom/settings', 'group/workspaces', 'custom/session', 'group/media'], 'modules-center': ['group/date-weather', 'cpu', 'memory'], 'modules-right': ['custom/ssh', 'custom/github', 'custom/activity', 'custom/keys', 'tray', 'hyprland/language', 'custom/vpn', 'network', 'bluetooth', 'custom/wireless-battery', 'custom/mic-indicator', 'pulseaudio#microphone', 'pulseaudio', 'backlight', 'battery', 'custom/recording', 'custom/notifications'], 'group/workspaces': ['custom/space', 'custom/ws1', 'custom/ws2', 'custom/ws3', 'custom/ws4', 'custom/ws5', 'custom/ws6', 'custom/ws7', 'custom/ws8', 'custom/ws9', 'custom/ws10'], 'group/date-weather': ['clock#date', 'clock#time', 'custom/weather']}


def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix='.settings-')
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(data)
        os.replace(temp,path)
    finally:Path(temp).unlink(missing_ok=True)


def backup(path):
    data=path.read_bytes()
    root=STATE/'settings-backups';root.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=root,prefix=f'{time.time_ns()}-',suffix='-'+path.name)
    with os.fdopen(fd,'wb') as stream:stream.write(data)
    return data


def run(args):
    result=subprocess.run(args,capture_output=True,text=True,timeout=8,check=True)
    return result.stdout.strip()


def monitors():return json.loads(run(['hyprctl','monitors','-j']))


def monitors_all():return json.loads(run(['hyprctl','monitors','all','-j']))


def scales():
    try:lines=(STATE/'display-scales.conf').read_text().splitlines()
    except FileNotFoundError:return {}
    result={}
    for line in lines:
        parts=line.split()
        if len(parts)==2 and re.fullmatch(r'[A-Za-z0-9_.:-]+',parts[0]):
            try:value=float(parts[1])
            except ValueError:continue
            if math.isfinite(value) and .75<=value<=3:result[parts[0]]=value
    return result


def set_scale(name,value):
    value=float(value)
    if not re.fullmatch(r'[A-Za-z0-9_.:-]+',name) or not math.isfinite(value) or not .75<=value<=3:raise ValueError('Scale must be between 0.75 and 3.0')
    current=next((m for m in monitors() if m['name']==name),None)
    if not current:raise ValueError('Display disconnected. Refresh the display list.')
    old=float(current['scale'])
    def apply(scale):
        reply=run(['hyprctl','eval',f'homelet_set_scale("{name}", {scale:g})'])
        if 'error' in reply.lower():raise RuntimeError(reply)
    apply(value)
    try:
        time.sleep(.25)
        actual=next((m for m in monitors() if m['name']==name),None)
        if not actual or abs(float(actual['scale'])-value)>.02:raise ValueError('This display did not accept that scale. Try another value.')
        data=scales();data[name]=value
        atomic(STATE/'display-scales.conf',''.join(f'{key} {val:g}\n' for key,val in sorted(data.items())).encode())
    except Exception:
        apply(old);raise
    return old


def bar_path():return (CONFIG/'waybar/config.jsonc').resolve()


def read_bar():
    # Let ships JSON in a .jsonc file. Refuse custom syntax rather than strip comments.
    data=json.loads(bar_path().read_text())
    if not isinstance(data,dict):raise ValueError('Settings supports the Let single-bar configuration')
    return data


def module_list(data,section):
    value=data.get(section,{}) if section.startswith('group/') else data
    result=value.get('modules' if section.startswith('group/') else section,[])
    if not isinstance(result,list) or not all(isinstance(item,str) for item in result):raise ValueError('Invalid Waybar module list')
    return list(result)


def candidates(data,section):
    pool = DEFAULTS[section] if section.startswith('group/') else [name for key, names in DEFAULTS.items() if key.startswith('modules-') for name in names]
    if section == 'modules-right':pool = pool + ['cffi/let-motion']
    return list(dict.fromkeys(module_list(data,section)+[name for name in pool if name in data]))


def edit_module(section,module,enabled=None,direction=0):
    if section not in SECTIONS:raise ValueError('Unknown panel section')
    data=read_bar();names=module_list(data,section)
    if module not in candidates(data,section):raise ValueError('Unknown module')
    if enabled is False:names=[name for name in names if name!=module]
    elif enabled is True and module not in names:names.append(module)
    if direction and module in names:
        a=names.index(module);b=max(0,min(len(names)-1,a+(-1 if direction<0 else 1)))
        names[a],names[b]=names[b],names[a]
    if section.startswith('group/'):data[section]['modules']=names
    else:data[section]=names
    write_bar(data)


def apply_panel_layout():
    data=read_bar()
    for key in ('modules-left','modules-center','modules-right'):
        data[key]=list(DEFAULTS[key])
    if 'cffi/let-motion' in data:data['modules-right'].append('cffi/let-motion')
    data.setdefault('tray',{'icon-size':18,'spacing':10})
    write_bar(data)


WAYBAR_POSITIONS=('top','bottom','left','right')


def waybar_position():
    try:
        pos=str(read_bar().get('position','top')).strip().lower()
    except (OSError,ValueError):
        return 'top'
    return pos if pos in WAYBAR_POSITIONS else 'top'


def _restart_waybar():
    """Restart the stock Waybar instance so orientation/edge changes take effect cleanly."""
    uid=str(os.getuid())
    lookup=subprocess.run(['pgrep','-u',uid,'-fx','(/usr/bin/)?waybar'],capture_output=True,text=True,timeout=5)
    if lookup.returncode not in (0,1):
        raise RuntimeError('Could not inspect Waybar process')
    pids=lookup.stdout.split()
    if len(pids)==1:
        pid=int(pids[0])
        try:
            os.kill(pid,15)
        except ProcessLookupError:
            pass
        for _ in range(40):
            cur=subprocess.run(['pgrep','-u',uid,'-fx','(/usr/bin/)?waybar'],capture_output=True,text=True,timeout=5).stdout.split()
            if str(pid) not in cur:
                if not cur:
                    subprocess.run(['hyprctl','eval','hl.exec_cmd("waybar")'],check=True,capture_output=True,timeout=5)
                return
            time.sleep(.05)
    result=subprocess.run(['pkill','-USR2','-u',uid,'-x','waybar'],capture_output=True,timeout=5)
    if result.returncode not in (0,1):
        raise RuntimeError('Could not reload Waybar')


# Narrow faces for stock modules. Waybar keeps running their original commands,
# including the full tooltips, scroll actions and per-state CSS classes.
SIDE_FACES = {
    'clock#date': {'format': '{:%d}', 'tooltip-format': '{:%A, %d %B}'},
    'clock#time': {'format': '{0:%H}\n{0:%M}', 'justify': 'center'},
    'custom/weather': {'format': '{alt}'},
    'cpu': {'format': '\n{usage}%', 'justify': 'center'},
    'memory': {'format': '󰍛\n{percentage}%', 'justify': 'center'},
    'network': {'format-wifi': '', 'format-ethernet': '', 'format-disconnected': ''},
    'bluetooth': {'format': '', 'format-on': '', 'format-off': '', 'format-disabled': '',
                  'format-connected': '', 'format-no-controller': ''},
    'pulseaudio': {'format': '{icon}'},
    'backlight': {'format': ''},
    'battery': {'format': '{icon}', 'format-charging': '', 'format-full': ''},
    'tray': {'spacing': 2, 'icon-size': 16},
    'hyprland/language': {'max-length': 3},
    'custom/ssh': {'format': '', 'hide-empty-text': True},
    'custom/github': {'format': ''},
    'custom/activity': {'format': '󰔟'},
    'custom/keys': {'format': ''},
    'custom/vpn': {'format': '{text:.1}'},
    'custom/wireless-battery': {'format': '', 'hide-empty-text': True},
    'custom/media-title': {'format': '', 'hide-empty-text': True, 'rotate': 0, 'max-length': 3},
    'custom/recording': {'format': '●', 'hide-empty-text': True},
    'custom/equalizer': {'max-length': 4},
    **{f'custom/ws{i}': {'max-length': 4} for i in range(1, 11)},
}


def _side_faces(data, vertical):
    # Store only overridden presentation fields, never a copy of the user's
    # module definitions. Missing fields are removed again on undocking.
    saved = data.get('let-horizontal-faces')
    media = data.get('custom/media-title', {})
    if (saved is None and data.get('position') in ('left', 'right')
            and media.get('rotate') in (90, 270) and media.get('max-length') == 18):
        # Pre-compact Let sidebars rotated the original title.
        media.pop('rotate')
        media['max-length'] = 32
    if saved is not None:
        for name, fields in saved.items():
            module = data.get(name)
            if not isinstance(module, dict):
                continue
            for key, value in SIDE_FACES.get(name, {}).items():
                if module.get(key) == value:  # Keep edits made while docked.
                    if key in fields:
                        module[key] = fields[key]
                    else:
                        module.pop(key)
    if not vertical:
        data.pop('let-horizontal-faces', None)
        return
    saved = data['let-horizontal-faces'] = {}
    for name, overrides in SIDE_FACES.items():
        module = data.get(name)
        if isinstance(module, dict):
            saved[name] = {key: module[key] for key in overrides if key in module}
            module.update(overrides)


def position_bar(data, pos):
    """Apply edge geometry and faces in memory, also used to migrate old bars."""
    if pos not in WAYBAR_POSITIONS:
        raise ValueError('Panel position must be top, bottom, left, or right')
    vertical = pos in ('left', 'right')
    _side_faces(data, vertical)
    data['position'] = pos
    data.pop('height' if vertical else 'width', None)
    data['width' if vertical else 'height'] = 44 if vertical else 40
    for edge in WAYBAR_POSITIONS:
        end = (edge in ('top', 'bottom')) == vertical
        data['margin-' + edge] = 8 if end else (6 if edge == pos else 0)
    data['spacing'] = 0 if vertical else 2
    for key in ('group/workspaces', 'group/date-weather', 'group/media'):
        if isinstance(data.get(key), dict):
            data[key]['orientation'] = 'vertical' if vertical else 'horizontal'


def write_bar(data, restart=False):
    path = bar_path()
    before = backup(path)
    atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
    try:
        if restart:
            _restart_waybar()
        else:
            result = subprocess.run(['pkill', '-USR2', '-u', str(os.getuid()), '-x', 'waybar'],
                                    capture_output=True, timeout=5)
            if result.returncode not in (0, 1):
                raise RuntimeError('Could not reload Waybar')
    except Exception:
        atomic(path, before)
        raise


def set_waybar_position(position):
    pos = str(position or '').strip().lower()
    data = read_bar()
    position_bar(data, pos)
    write_bar(data, restart=True)
    return pos


def desktop_widgets():
    import widget_layout as layouts
    return layouts.load()


def lock_widgets(name,screen):
    import lock_layout
    return lock_layout.items(name,screen)


def remove_desktop_widget(monitor,widget_id):
    import widget_layout as layouts
    data=layouts.load()
    items=[item for item in data.get(monitor,[]) if item['id']!=widget_id]
    layouts.save_monitor(monitor,items)
    return items


def remove_lock_widget(monitor,widget_id,screen):
    import lock_layout
    items=[item for item in lock_layout.items(monitor,screen) if item['id']!=widget_id or item['kind']=='password']
    lock_layout.save(monitor,items,screen)
    return lock_layout.items(monitor,screen)


def reset_lock_layout(monitor,screen):
    import lock_layout
    defaults=lock_layout.defaults(screen)
    lock_layout.save(monitor,defaults,screen)
    return lock_layout.items(monitor,screen)


def workspace_mode():
    try:
        value=json.loads((STATE/'workspaces.json').read_text()).get('mode')
        return value if value in ('numbers','icons','mixed') else 'numbers'
    except (OSError,ValueError,AttributeError):return 'numbers'


def set_workspace_mode(mode):
    if mode not in ('numbers','icons','mixed'):raise ValueError('Unknown workspace style')
    atomic(STATE/'workspaces.json',(json.dumps({'mode':mode})+'\n').encode())
