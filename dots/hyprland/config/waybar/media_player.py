#!/usr/bin/env python3
"""MPRIS title stream and a separate play/pause button, without an audio sampler."""
import html
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time


def state_path():
    runtime=Path(os.environ['XDG_RUNTIME_DIR']) if os.getenv('XDG_RUNTIME_DIR') else Path(tempfile.gettempdir())/f'homelet-media-{os.getuid()}'
    runtime.mkdir(mode=0o700,parents=True,exist_ok=True)
    return runtime/'homelet-media.json'


def select_player(rows):
    eligible=[row for row in rows if row.get('status') in ('playing','paused')]
    return min(eligible,key=lambda row:(row['status']!='playing',row['instance'])) if eligible else None


def render(row,control=False):
    if not row:return {'text':'','class':'idle','tooltip':'No active media'}
    title=' '.join(str(row.get('title') or 'Media').split())[:500]
    artist=' '.join(str(row.get('artist') or '').split())[:300]
    label=title+(' · '+artist if artist else '')
    capable=row.get('can_toggle',False)
    tooltip=label+'\n'+str(row.get('player') or row['instance'])
    if control:tooltip+='\n'+('Pause' if row['status']=='playing' else 'Play') if capable else '\nPlayback control unavailable'
    text=('' if row['status']=='playing' else '') if control else label
    return {'text':html.escape(text),'class':row['status'],'tooltip':html.escape(tooltip)}


def read_state():
    try:
        data=json.loads(state_path().read_text())
        if time.time()-data['updated']>65:return None
        row=data.get('player')
        if row and re.fullmatch(r'[A-Za-z0-9_.-]+',str(row.get('instance',''))):return row
    except (OSError,ValueError,TypeError,KeyError):pass
    return None


def toggle():
    row=read_state()
    if row and row.get('can_toggle'):
        # Target exactly the instance whose title is displayed, never all players.
        subprocess.run(['playerctl','--player='+row['instance'],'play-pause'],capture_output=True,timeout=4,check=True)


def watch():
    import gi
    gi.require_version('Playerctl','2.0')
    from gi.repository import Playerctl, GLib
    manager=Playerctl.PlayerManager();loop=GLib.MainLoop();last=[None];pending=[None]
    def publish():
        pending[0]=None;rows=[]
        for player in manager.props.players:
            try:
                metadata=player.props.metadata.unpack() if player.props.metadata else {}
                artist=metadata.get('xesam:artist') or []
                if isinstance(artist,list):artist=', '.join(str(value) for value in artist)
                status=player.props.playback_status.value_nick.lower()
                rows.append({'instance':player.props.player_instance,'player':player.props.player_name,
                    'status':status,'title':metadata.get('xesam:title') or 'Media','artist':artist,
                    'can_toggle':player.props.can_control and (player.props.can_pause if status=='playing' else player.props.can_play)})
            except (GLib.Error,ValueError,TypeError,AttributeError):continue
        row=select_player(rows);path=state_path()
        fd,temporary=tempfile.mkstemp(dir=path.parent,prefix='.media-')
        try:
            with os.fdopen(fd,'w') as stream:json.dump({'updated':time.time(),'pid':os.getpid(),'player':row},stream)
            os.replace(temporary,path)
        finally:Path(temporary).unlink(missing_ok=True)
        result=json.dumps(render(row),ensure_ascii=False)
        if result!=last[0]:
            last[0]=result
            try:print(result,flush=True)
            except BrokenPipeError:loop.quit();return False
            subprocess.run(['pkill','-u',str(os.getuid()),'-RTMIN+8','-x','waybar'],capture_output=True,timeout=2)
        return False
    def schedule(*_):
        if pending[0] is None:pending[0]=GLib.timeout_add(60,publish)
    def attach(name):
        try:
            player=Playerctl.Player.new_from_name(name)
            player.connect('metadata',schedule);player.connect('playback-status',schedule)
            player.connect('notify::can-control',schedule);player.connect('notify::can-pause',schedule);player.connect('notify::can-play',schedule)
            manager.manage_player(player)
        except GLib.Error:pass
        schedule()
    manager.connect('name-appeared',lambda _,name:attach(name))
    manager.connect('player-vanished',schedule)
    for name in manager.props.player_names:attach(name)
    def heartbeat():schedule();return True
    timer=GLib.timeout_add_seconds(30,heartbeat)
    for sig in (signal.SIGTERM,signal.SIGINT):GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,sig,lambda:loop.quit() or False)
    schedule()
    try:loop.run()
    finally:
        GLib.source_remove(timer)
        if pending[0] is not None:GLib.source_remove(pending[0])
        try:
            path=state_path()
            if json.loads(path.read_text()).get('pid')==os.getpid():path.unlink(missing_ok=True)
        except (OSError,ValueError):pass


def main():
    mode=sys.argv[1] if len(sys.argv)>1 else 'watch'
    try:
        if mode=='watch':watch()
        elif mode=='control':print(json.dumps(render(read_state(),control=True),ensure_ascii=False))
        elif mode=='toggle':toggle()
        else:return 2
    except (OSError,ValueError,ImportError,subprocess.SubprocessError):
        if mode!='toggle':print(json.dumps({'text':'','class':'unavailable','tooltip':'Media player unavailable'}),flush=True)
        return 1
    return 0

if __name__=='__main__':raise SystemExit(main())
