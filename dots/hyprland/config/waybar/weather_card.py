"""On-demand weather artwork for the Waybar popup, separate from desktop widgets."""
import math
from pathlib import Path
import sys
import threading
import types

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hypr/material'))
import widgets
from widgets import color, fitted_text, text, weather_condition, weather_icon
from gi.repository import Gtk, GLib
import palettes
import weather

def draw_weather(self,cr,w,h):
    data=self.app.weather_data;accent,fg,muted=self.app.colors[3:6]
    kind,label=weather_condition(data.get('code'),data.get('day',True))
    # Original Cairo composition inspired by Serpantinum's Material weather face:
    # paired scalloped medallions, a small feels-like satellite and forecast rail.
    cr.save();cr.translate(4,22)
    self.draw_live(cr,108,108,{'kind':'cookie6','animated':False})
    cr.restore()
    cr.save();cr.translate(58,76);cr.scale(.61,.61)
    weather_icon(cr,0,0,kind,data.get('day',True),self.app.colors[1],self.app.colors[1]);cr.restore()
    cr.save();cr.translate(100,30)
    self.draw_live(cr,84,84,{'kind':'cookie12','animated':False});cr.restore()
    degrees=lambda value:'—' if value is None else f'{value:.0f}°'
    fitted_text(cr,degrees(data.get('temperature')),142,83,34,self.app.colors[1],70,center=True)
    color(cr,accent,.35);cr.arc(174,109,20,0,math.tau);cr.fill()
    text(cr,'Feels',174,105,7,fg,center=True)
    text(cr,degrees(data.get('apparent')),174,119,12,fg,center=True)
    fitted_text(cr,data.get('city','Weather'),12,18,14,fg,276)
    fitted_text(cr,label if data else 'Unavailable' if self.app.weather_offline else 'Loading…',202,49,12,fg,92)
    for line,y in [(f"↑ {degrees(data.get('high'))}  ↓ {degrees(data.get('low'))}",70),
                   ('Wind '+(f"{data['wind']:.1f} m/s" if data.get('wind') is not None else '—'),90),
                   ('Humidity '+(f"{data['humidity']:.0f}%" if data.get('humidity') is not None else '—'),110)]:
        fitted_text(cr,line,202,y,10,muted,92)
    forecast=[{'time':'Now',**data},*data.get('hourly',[])][:6]
    for i,entry in enumerate(forecast):
        x=25+i*50
        stamp=entry.get('time','Now');stamp=stamp[11:16] if 'T' in stamp else stamp
        text(cr,stamp,x,143,9,accent if i==0 else muted,center=True)
        cr.save();cr.translate(x,157);cr.scale(.20,.20)
        icon,_=weather_condition(entry.get('code'),entry.get('day',True))
        weather_icon(cr,0,0,icon,entry.get('day',True),accent,fg);cr.restore()
        text(cr,degrees(entry.get('temperature')),x,180,12,fg,center=True)
    text(cr,'Offline · last reading' if self.app.weather_offline and data else 'Open-Meteo',w/2,189,7,muted,center=True)


def add_weather(box, window):
    context=types.SimpleNamespace(colors=palettes.PALETTES[palettes.selected()],weather_data={},weather_offline=False)
    painter=object.__new__(widgets.Surface);painter.app=context
    area=Gtk.DrawingArea();area.set_size_request(420,266)
    def draw(_,cr):
        cr.save();cr.scale(1.4,1.4)
        draw_weather(painter,cr,300,190)
        cr.restore()
        return False
    area.connect('draw',draw)
    box.pack_start(area,False,False,0)
    alive=[True]
    window.connect('destroy',lambda *_:alive.__setitem__(0,False))
    def received(data,error):
        if not alive[0]:return False
        context.weather_data=data;context.weather_offline=error;area.queue_draw()
        return False
    def fetch():
        try:data=weather.weather(details=True);error=False
        except (OSError,ValueError,TypeError,KeyError):data={};error=True
        GLib.idle_add(received,data,error)
    threading.Thread(target=fetch,daemon=True).start()
