"""Separate lock layout; generate native Hyprlock authentication and image widgets."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import widget_layout as layouts

STATE=layouts.STATE.with_name('lock-widgets.json')
SETTINGS_STATE=STATE.with_name('lock-settings.json')
RUNTIME=Path(os.getenv('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'homelet-lock'
ANIMATION_STYLES=(
    ('gates', 'Split gates', 'Top and bottom curtain gates with accent rim (Caelestia + Serpantinum).'),
    ('lock', 'Caelestia lock', 'Rotating squircle padlock morphing to and from fullscreen (Caelestia).'),
    ('fade', 'Crossfade', 'Minimalist soft fade without extra transition artwork.'),
)
VALID_ANIMATIONS={key for key, _, _ in ANIMATION_STYLES}


def load_settings():
    try:
        data=json.loads(SETTINGS_STATE.read_text())
    except (OSError, ValueError):
        data={}
    if not isinstance(data, dict):
        data={}
    animation=data.get('animation', 'gates')
    if animation not in VALID_ANIMATIONS:
        animation='gates'
    return {'animation': animation}


def save_settings(values):
    animation=str((values or {}).get('animation', 'gates')).strip()
    if animation not in VALID_ANIMATIONS:
        raise ValueError('Unknown lock animation style')
    result={'animation': animation}
    write(SETTINGS_STATE, json.dumps(result, indent=2) + '\n')
    return result


def defaults(screen):
    sw,sh=screen
    result=[]
    for kind,x,y in [('clock',sw/2-130,sh/2-310),('date',sw/2-160,sh/2+5),
                     ('password',sw/2-160,sh/2+60),('user',sw/2-160,sh/2+135),('hint',sw/2-160,sh-60)]:
        _,w,h=layouts.ALL_SPECS[kind]
        result.append(layouts.fit(layouts.normalize(dict(kind=kind,id='lock-'+kind,x=x/sw,y=y/sh,w=w/sw,h=h/sh)),screen))
    return result


def ensure_password(items,screen):
    result=[];password=False
    for item in items[:32]:
        item=layouts.normalize(item)
        if item is None:continue
        if item['kind']=='password':
            if password:continue
            password=True
        result.append(layouts.fit(item,screen))
    if not password:
        result=result[:31]+[next(i for i in defaults(screen) if i['kind']=='password')]
    return result[:32]


def items(name,screen):
    return ensure_password(layouts.load(STATE).get(name,defaults(screen)),screen)


def save(name,values,screen):
    layouts.save_monitor(name,ensure_password(values,screen),STATE)


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix='.lock-')
    try:
        with os.fdopen(fd,'w') as stream:stream.write(value)
        os.replace(temp,path)
    finally:Path(temp).unlink(missing_ok=True)


def frame(job,app):
    import cairo
    from widgets import Surface
    item=job['item'];_,w,h=layouts.ALL_SPECS[item['kind']]
    # Render at the displayed pixel size to keep scaled clocks and shapes crisp.
    pw,ph=job['pixels']
    image=cairo.ImageSurface(cairo.FORMAT_ARGB32,pw,ph);cr=cairo.Context(image);cr.scale(pw/w,ph/h)
    painter=object.__new__(Surface);painter.app=app;painter.lock=True;painter.draw_item(cr,w,h,item)
    path=Path(job['path']);fd,temporary=tempfile.mkstemp(dir=path.parent,prefix='.frame-');os.close(fd)
    try:image.write_to_png(temporary);os.replace(temporary,path)
    finally:Path(temporary).unlink(missing_ok=True)


def prepare(screens,app):
    from wallpaper_library import STATE as wallpapers, DEFAULT
    RUNTIME.mkdir(parents=True,exist_ok=True,mode=0o700)
    colors=app.colors;rgb=lambda n:'rgb('+colors[n][1:]+')'
    background=wallpapers/'current.png'
    if not background.exists():background=DEFAULT
    anim=load_settings()['animation']
    fade_in, fade_out=(6, 4) if anim == 'fade' else (9, 8)
    common=f'''# Generated from lock-widgets.json. PAM and session ownership belong to Hyprlock.
general {{
    hide_cursor = true
    #TRANSITION_COLOR
    #TRANSITION_STYLE
}}
background {{
    path = {background}
    color = {rgb(1)}
    blur_passes = 0
}}
animations {{
    enabled = true
    bezier = gateIn, 0.22, 1, 0.36, 1
    bezier = gateOut, 0.25, 0.9, 0.2, 1
    bezier = material, 0.3, 0, 0.15, 1
    animation = fadeIn, 1, {fade_in}, gateIn
    animation = fadeOut, 1, {fade_out}, gateOut
    animation = inputFieldColors, 1, 3, material
    animation = inputFieldWidth, 1, 3, material
    animation = inputFieldDots, 1, 2, material
}}
'''
    blocks=[];jobs=[]
    for name,(sw,sh,scale) in screens.items():
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+',name):continue
        for item in items(name,(sw,sh)):
            kind=item['kind'];x,y,w,h=[item[k]*s*scale for k,s in zip(('x','y','w','h'),(sw,sh,sw,sh))]
            position=f'    monitor = {name}\n    halign = left\n    valign = top\n    position = {round(x)}, {-round(y)}\n'
            if kind=='password':
                blocks.append('input-field {\n'+position+f'''    size = {round(w)}, {round(h)}
    outline_thickness = {max(2,round(scale*2))}
    rounding = {round(h/2)}
    outer_color = {rgb(3)}
    inner_color = {rgb(1)}
    font_color = {rgb(4)}
    check_color = {rgb(3)}
    fail_color = {rgb(5)}
    font_family = Google Sans
    placeholder_text = Password
    fail_text = Try again · $ATTEMPTS
    fade_on_empty = false
    dots_size = 0.30
    dots_spacing = 0.35
    dots_center = true
    dots_text_format = ✦
    zindex = 20
}}
''');continue
            if kind in layouts.LOCK_SPECS:
                value={'date':'cmd[update:60000] date +"%A, %d %B"','user':'$USER · $LAYOUT[EN,RU]','hint':'Enter to unlock'}[kind]
                # Native labels use their center as the editor's box center.
                position=f'    monitor = {name}\n    halign = center\n    valign = center\n    position = {round(x+w/2-sw*scale/2)}, {round(sh*scale/2-y-h/2)}\n'
                blocks.append('label {\n'+position+f'    text = {value}\n    font_family = Google Sans\n    font_size = {round((16 if kind=='date' else 12)*h/layouts.LOCK_SPECS[kind][2]*.75)}\n    color = {rgb(5)}\n    zindex = 10\n}}\n');continue
            token=hashlib.sha256((name+'\0'+item['id']).encode()).hexdigest()[:24]
            path=RUNTIME/(token+'.png')
            job={'item':item,'path':str(path),'pixels':[max(1,round(w)),max(1,round(h))]}
            frame(job,app);jobs.append(job)
            blocks.append('image {\n'+position+f'    path = {path}\n    size = {max(1,round(min(w,h)))}\n    rounding = 0\n    border_size = 0\n    reload_time = 1\n    #FAST_RELOAD\n}}\n')
    if not screens:return
    full=common+'\n'.join(blocks)
    # Stock fallback accepts only upstream options.
    write(RUNTIME/'fallback.conf',full.replace('    #FAST_RELOAD\n','').replace('    #TRANSITION_COLOR\n','').replace('    #TRANSITION_STYLE\n','').replace('dots_text_format = ✦', 'dots_text_format ='))
    write(RUNTIME/'lock.conf',full.replace('#FAST_RELOAD','reload_time_ms = 50').replace('#TRANSITION_COLOR','transition_color = 0xff'+colors[3][1:]).replace('#TRANSITION_STYLE',f'transition_style = {anim}'))
    write(RUNTIME/'jobs.json',json.dumps({'jobs':jobs,'colors':colors,'weather':app.weather_data}))
