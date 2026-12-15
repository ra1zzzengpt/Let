"""Selectable shell palettes, stored separately from personal configuration."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

PALETTES = {
    'mono': ('Monochrome', '#1f1f1f', '#2d2d2d', '#c5c5c5', '#e3e3e3', '#c6c6c6'),
    'sage': ('Sage', '#1b231d', '#2a382d', '#b5d4ad', '#e1e8dc', '#bfcbb9'),
    'forest': ('Forest', '#14221d', '#20382c', '#80cba1', '#d7eadd', '#a9c9b4'),
    'ocean': ('Ocean', '#17212b', '#283745', '#a2c9eb', '#deE7f0', '#b9c9d9'),
    'lavender': ('Lavender', '#241f2b', '#373040', '#d0bcff', '#e9e0ef', '#cac4d0'),
    'sand': ('Sand', '#272219', '#3b3326', '#dfc48d', '#eee3cf', '#d0c4ac'),
    'burgundy': ('Burgundy', '#2c101a', '#521c30', '#ff9eb6', '#ffe1e7', '#ddb5c1'),
    'copper': ('Copper', '#2a1c17', '#452c23', '#ffb28c', '#ffe4d5', '#d9bfb1'),
    'lagoon': ('Lagoon', '#102425', '#193c3e', '#79dfd4', '#d6f4f0', '#accdca'),
    'indigo': ('Indigo', '#191b31', '#2c3052', '#adbaff', '#e3e5ff', '#bdc1df'),
    'plum': ('Plum', '#29192a', '#432744', '#f4a8e7', '#ffe0f8', '#d9b8d3'),
    'lime': ('Lime', '#202512', '#343e20', '#c4e675', '#eaf2d5', '#c4cda9'),
}
CONFIG = Path(os.getenv('XDG_CONFIG_HOME',Path.home()/'.config'))
STATE = Path(os.getenv('XDG_STATE_HOME',Path.home()/'.local/state'))/'homelet/palette.json'


def css(name):
    _,surface,raised,accent,text,muted=PALETTES[name]
    return '\n'.join(f'@define-color {key} {value};' for key,value in {
        'surface':surface,'raised':raised,'primary':accent,'text':text,'muted':muted,
        'on_primary':surface,'sage':accent,'outline':raised,'error':accent}.items()) + '''
window { background: @surface; }
window#waybar { background: transparent; }
.card, .preview { background: @raised; }
.current { border: 2px solid @primary; }
.modules-left, .modules-center, .modules-right { background: @surface; }
.popup-emblem, .metric-card { background: @raised; }
.popup-title, .metric-value, .volume-value { color: @primary; }
.primary { background: @primary; }
.primary label { color: @on_primary; }
'''


def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix='.palette-')
    try:
        with os.fdopen(fd,'w') as f:f.write(text)
        os.replace(temp,path)
    finally:Path(temp).unlink(missing_ok=True)


def selected():
    try:
        name=json.loads(STATE.read_text())['palette']
        return name if name in PALETTES else 'mono'
    except (OSError,ValueError,KeyError,TypeError):return 'mono'


def apply(name):
    # Named, fixed palettes only: no user text becomes Lua or a shell command.
    _,surface,raised,accent,*_=PALETTES[name]
    write(CONFIG/'waybar/colors.css',css(name))
    write(CONFIG/'hypr/material/colors.lua',
          'hl.config({ general = { col = { active_border = "rgb('+accent[1:]+')", inactive_border = "rgb('+raised[1:]+')" } } })\n')
    write(STATE,json.dumps({'palette':name})+'\n')
    subprocess.run([sys.executable,str(CONFIG/'hypr/material/wallpaper_library.py')],
                   capture_output=True,timeout=30,check=True)
    subprocess.run(['hyprctl','reload'],capture_output=True,timeout=5,check=True)
    subprocess.run(['pkill','-USR2','-u',str(os.getuid()),'-x','waybar'],capture_output=True)
