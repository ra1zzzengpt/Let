#!/usr/bin/env python3
"""No windows or input: publish widget frames consumed by the real session locker."""
import json
import signal
import types
import os
import sys
import time
from pathlib import Path
import widgets as w
import lock_layout as layout


def main():
    parent=int(sys.argv[1])
    if len(sys.argv)>2:layout.RUNTIME=Path(sys.argv[2])
    data=json.loads((layout.RUNTIME/'jobs.json').read_text())
    app=w.Widgets();app.colors=tuple(data['colors']);app.weather_data=data.get('weather',{})
    w.font_setup();loop=w.GLib.MainLoop()
    class Output:
        def __init__(self,job):self.job=job;self.items=[job['item']];self.area=self;self.dirty=True
        def rect(self,item):return (0,0,*self.job['pixels'])
        def queue_draw(self):self.dirty=True
        def queue_draw_area(self,*args):self.dirty=True
        def flush(self):
            if self.dirty:layout.frame(self.job,app);self.dirty=False
    app.views={str(i):Output(job) for i,job in enumerate(data['jobs'])}
    for view in app.views.values():view.flush()
    app.sync_data()
    def flush():
        if os.getppid()!=parent:loop.quit();return False
        for view in app.views.values():view.flush()
        return True
    w.GLib.timeout_add(50,flush)
    w.GLib.timeout_add_seconds(5,app.tick)
    app.clock_timer=w.GLib.timeout_add(max(1,int((60-time.time()%60)*1000)),app.clock_tick)
    w.GLib.unix_signal_add(w.GLib.PRIORITY_DEFAULT,signal.SIGTERM,lambda:loop.quit() or False)
    try:loop.run()
    finally:
        app.feeds.stop()
        app.audio.stop()

if __name__=='__main__':main()
