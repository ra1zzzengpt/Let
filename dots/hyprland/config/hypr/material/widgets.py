#!/usr/bin/env python3
"""Desktop widgets and a per-monitor drag/resize editor using GTK layer-shell."""
import ctypes
import getpass
import datetime as dt
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
import uuid

import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
gi.require_version('GtkLayerShell','0.1')
gi.require_foreign('cairo')
from gi.repository import Gtk, Gdk, Gio, GLib, GtkLayerShell as Layer
import cairo

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'waybar'))
import palettes
import popup_position
import typing_sound
import weather
from material_surface import flower, draw_surface
import widget_layout as layouts
import lock_layout
from widget_feeds import Feeds, FAMILIES
from widget_audio import Spectrum
from widget_metrics import Metrics, KINDS as METRIC_KINDS
from wallpaper_library import STATE as WALLPAPER_STATE, DEFAULT as DEFAULT_WALLPAPER

PIXEL_SHAPES=json.loads(Path(__file__).with_name('pixel_shapes.json').read_text())
LIVE_KINDS={'sparkles','bloom','orbit','clover','ribbon','constellation','comet','pinwheel','ripple',
            'cookie4','cookie6','cookie7','cookie9','cookie12','puffy','sunny'}
STATIC_KINDS={'diamond','soft_diamond','hexagon','triangle','arch','burst','heart'}
MATERIAL_SHAPES={'cookie4','cookie6','cookie7','cookie9','cookie12','puffy','sunny'}


def font_setup():
    # Register the bundled OFL numeric font for this process only.
    lib=ctypes.CDLL('libfontconfig.so.1')
    lib.FcConfigGetCurrent.restype=ctypes.c_void_p
    lib.FcConfigAppFontAddFile.argtypes=[ctypes.c_void_p,ctypes.c_char_p]
    lib.FcConfigAppFontAddFile(lib.FcConfigGetCurrent(),os.fsencode(HERE/'homelet_bubble.ttf'))


def color(cr,value,alpha=1):
    cr.set_source_rgba(*(int(value[i:i+2],16)/255 for i in (1,3,5)),alpha)


def rounded(cr,x,y,w,h,r):
    r=min(r,w/2,h/2);cr.new_sub_path()
    for cx,cy,a in [(x+w-r,y+r,-math.pi/2),(x+w-r,y+h-r,0),(x+r,y+h-r,math.pi/2),(x+r,y+r,math.pi)]:
        cr.arc(cx,cy,r,a,a+math.pi/2)
    cr.close_path()


def rounded_polygon(cr,sides,radius,roundness=.22):
    """Material You cookie: a regular polygon with softly rounded corners.

    Even-sided cookies sit on a flat edge; odd-sided ones point up. The radius is
    the distance to a vertex, so every cookie fits the same square.
    """
    start=-math.pi/2+(math.pi/sides if sides%2==0 else 0)
    points=[(radius*math.cos(start+i*math.tau/sides),radius*math.sin(start+i*math.tau/sides)) for i in range(sides)]
    cr.new_sub_path()
    for i in range(sides):
        x,y=points[i];px,py=points[i-1];nx,ny=points[(i+1)%sides]
        ax,ay=x+(px-x)*roundness,y+(py-y)*roundness
        bx,by=x+(nx-x)*roundness,y+(ny-y)*roundness
        if i:cr.line_to(ax,ay)
        else:cr.move_to(ax,ay)
        cr.curve_to(x,y,x,y,bx,by)
    cr.close_path()


def text(cr,value,x,y,size,fill,family='Google Sans',center=False):
    cr.select_font_face(family,cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    if center:
        ext=cr.text_extents(value);x-=(ext.width/2+ext.x_bearing)
    cr.move_to(x,y);cr.text_path(value)
    cr.set_source_rgba(0,0,0,.55);cr.set_line_width(2);cr.stroke_preserve()
    color(cr,fill);cr.fill()


def fitted_text(cr,value,x,y,size,fill,width,center=False):
    cr.select_font_face('Google Sans');cr.set_font_size(size)
    ext=cr.text_extents(value)
    text(cr,value,x,y,min(size,size*width/max(1,ext.width)),fill,center=center)


def bubble_digit(cr, digit, fill=None, gap=0.0):
    """Draw a puffy Pixel Inflate-style digit (0-9) in a 120-unit centered grid.

    When ``gap > 0``, clears the expanded halo using OPERATOR_CLEAR so overlapping
    digits keep a clean transparent separation on any wallpaper.
    """
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    clearing = gap > 0.0
    if clearing:
        cr.set_operator(cairo.OPERATOR_CLEAR)
    else:
        cr.set_operator(cairo.OPERATOR_OVER)
        if fill is not None:
            color(cr, fill)

    if digit == '0':
        cr.save()
        cr.scale(54 + gap, 59 + gap)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        if not clearing:
            cr.set_operator(cairo.OPERATOR_CLEAR)
            rounded(cr, -12, -21.5, 24, 43, 12)
            cr.fill()
            cr.set_operator(cairo.OPERATOR_OVER)
        return

    if digit == '1':
        cr.set_line_width(39.0 + gap * 2.0)
        cr.move_to(-23, -21)
        cr.line_to(7, -39.5)
        cr.line_to(7, 39.5)
        cr.stroke()
    elif digit == '2':
        cr.set_line_width(35.0 + gap * 2.0)
        cr.move_to(-27, -25)
        cr.curve_to(-22, -43, 5, -45, 21, -35)
        cr.curve_to(33, -27, 30, -9, 13, 6)
        cr.curve_to(-4, 20, -18, 30, -28, 41.5)
        cr.line_to(27, 41.5)
        cr.stroke()
    elif digit == '3':
        cr.set_line_width(33.5 + gap * 2.0)
        cr.move_to(-25, -32)
        cr.curve_to(-12, -44, 19, -44, 26, -28)
        cr.curve_to(31, -15, 16, -4, -4, -3)
        cr.curve_to(20, -2, 34, 11, 29, 27)
        cr.curve_to(23, 43, -10, 45, -28, 32)
        cr.stroke()
    elif digit == '4':
        cr.set_line_width(30.5 + gap * 2.0)
        cr.move_to(16, 43)
        cr.line_to(16, -42)
        cr.line_to(-32, 15)
        cr.line_to(33, 15)
        cr.stroke()
        if not clearing:
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.move_to(2, -7)
            cr.line_to(2, 1)
            cr.line_to(-5, 1)
            cr.close_path()
            cr.set_line_width(4.0)
            cr.stroke_preserve()
            cr.fill()
            cr.set_operator(cairo.OPERATOR_OVER)
    elif digit == '5':
        cr.set_line_width(33.5 + gap * 2.0)
        cr.move_to(24, -41.5)
        cr.line_to(-20, -41.5)
        cr.line_to(-24, -10)
        cr.curve_to(-6, -16, 22, -10, 29, 9)
        cr.curve_to(34, 27, 19, 43, -3, 42)
        cr.curve_to(-16, 42, -25, 37, -29, 31)
        cr.stroke()
    elif digit == '6':
        cr.set_line_width(34.5 + gap * 2.0)
        cr.move_to(12, -41.5)
        cr.curve_to(-14, -35, -30, -12, -30, 14)
        cr.curve_to(-30, 34, -15, 42, 2, 42)
        cr.curve_to(22, 42, 31, 29, 30, 14)
        cr.curve_to(29, -2, 14, -10, -2, -9)
        cr.curve_to(-16, -8, -26, 1, -30, 13)
        cr.stroke()
        if not clearing:
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.save()
            cr.translate(0.5, 16.5)
            cr.scale(11.5, 10.5)
            cr.arc(0, 0, 1, 0, math.tau)
            cr.restore()
            cr.fill()
            cr.set_operator(cairo.OPERATOR_OVER)
    elif digit == '7':
        cr.set_line_width(37.0 + gap * 2.0)
        cr.move_to(-29, -40.5)
        cr.line_to(28, -40.5)
        cr.curve_to(16, -14, 2, 12, -9, 40.5)
        cr.stroke()
    elif digit == '8':
        cr.save()
        cr.translate(0, -27)
        cr.scale(44 + gap, 32.5 + gap)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        cr.save()
        cr.translate(0, 21)
        cr.scale(49 + gap, 38 + gap)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.restore()
        cr.fill()
        if not clearing:
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.save()
            cr.translate(0, -27)
            cr.scale(11.5, 11.5)
            cr.arc(0, 0, 1, 0, math.tau)
            cr.restore()
            cr.fill()
            cr.save()
            cr.translate(0, 21)
            cr.scale(13.5, 12.5)
            cr.arc(0, 0, 1, 0, math.tau)
            cr.restore()
            cr.fill()
            cr.set_operator(cairo.OPERATOR_OVER)
    elif digit == '9':
        cr.save()
        cr.rotate(math.pi)
        bubble_digit(cr, '6', fill, gap)
        cr.restore()


def sparkle(cr,r):
    cr.move_to(0,-r)
    cr.curve_to(r*.16,-r*.16,r*.16,-r*.16,r,0)
    cr.curve_to(r*.16,r*.16,r*.16,r*.16,0,r)
    cr.curve_to(-r*.16,r*.16,-r*.16,r*.16,-r,0)
    cr.curve_to(-r*.16,-r*.16,-r*.16,-r*.16,0,-r)
    cr.close_path();cr.fill()


def weather_condition(code,day=True):
    if code == 0:return ('clear','Sunny' if day else 'Clear night')
    if code in (1,2):return ('partly','Mostly sunny' if code == 1 and day else 'Partly cloudy')
    if code == 3:return ('cloud','Cloudy')
    if code in (45,48):return ('fog','Fog')
    if code in (51,53,55,56,57):return ('rain','Drizzle')
    if code in (61,63,65,66,67,80,81,82):return ('rain','Rain')
    if code in (71,73,75,77,85,86):return ('snow','Snow')
    if code in (95,96,99):return ('storm','Thunderstorms')
    return ('unknown','Weather')


def weather_icon(cr,x,y,kind,day,accent,fg):
    cr.save();cr.translate(x,y);cr.set_line_cap(cairo.LINE_CAP_ROUND);cr.set_line_join(cairo.LINE_JOIN_ROUND)
    if kind=='unknown':
        text(cr,'—',0,10,40,fg,center=True);cr.restore();return
    if kind in ('clear','partly'):
        cr.save()
        if kind=='partly':cr.translate(15,-16);cr.scale(.72,.72)
        if day:
            # Soft radiant outer aura + 12-petal Material sun + bright inner core
            color(cr,accent,.22);cr.arc(0,0,44,0,math.tau);cr.fill()
            color(cr,accent);flower(cr,0,0,38,12)
            color(cr,fg,.82);cr.arc(0,0,22,0,math.tau);cr.fill()
            color(cr,accent,.35);cr.arc(0,0,15,0,math.tau);cr.fill()
        else:
            # Crisp crescent moon + subtle starlight sparkles (no opaque cutout)
            color(cr,accent,.20);cr.arc(0,0,38,0,math.tau);cr.fill()
            color(cr,accent)
            cr.arc(0,0,31,math.pi*.42,math.pi*1.92)
            cr.curve_to(6,-25,-12,-8,7,30);cr.close_path();cr.fill()
            color(cr,fg,.9)
            cr.save();cr.translate(22,-22);sparkle(cr,8);cr.restore()
            cr.save();cr.translate(31,-5);sparkle(cr,4.5);cr.restore()
        cr.restore()
    if kind not in ('clear','unknown'):
        # Sculpted volumetric cloud with soft rim depth
        cr.move_to(-35,18);cr.curve_to(-58,18,-57,-14,-35,-15)
        cr.curve_to(-36,-44,8,-47,15,-20)
        cr.curve_to(48,-28,55,18,26,18);cr.close_path()
        color(cr,fg,.96);cr.fill_preserve()
        color(cr,accent,.32);cr.set_line_width(2.6);cr.stroke()
        color(cr,accent);cr.set_line_width(5)
        if kind=='rain':
            for xx,yy in ((-24,28),(-4,32),(16,28)):
                cr.move_to(xx,yy);cr.line_to(xx-6,yy+13)
            cr.stroke()
        elif kind=='snow':
            cr.set_line_width(2.6)
            for xx,yy in ((-23,33),(0,37),(23,33)):
                for a in (0,math.pi/3,2*math.pi/3):
                    dx,dy=6.5*math.cos(a),6.5*math.sin(a)
                    cr.move_to(xx-dx,yy-dy);cr.line_to(xx+dx,yy+dy)
            cr.stroke()
        elif kind=='storm':
            cr.move_to(2,21);cr.line_to(-13,40);cr.line_to(-1,40)
            cr.line_to(-8,57);cr.line_to(18,30);cr.line_to(5,30);cr.close_path();cr.fill()
        elif kind=='fog':
            cr.set_line_width(4.2)
            for yy,ww in ((28,33),(39,23)):
                cr.move_to(-ww,yy);cr.line_to(ww,yy)
            cr.stroke()
    cr.restore()


def weather_face(cr, data, colors, offline=False, *, panel=False):
    """Serpantinum-inspired weather face adapted to Let palettes. Desktop stays transparent."""
    _, surface, raised, accent, fg, muted = colors
    day = data.get('day', True)
    kind, description = weather_condition(data.get('code'), day)
    if not data:
        description = 'Unavailable' if offline else 'Loading…'

    def degrees(value):
        return '—' if value is None else f'{round(value)}°'

    def title(value, x, y, size, width, right=False):
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size)
        fitted = size * width / max(1, cr.text_extents(value).x_advance)
        cr.set_font_size(min(size, max(13, fitted)))
        if fitted < 13:
            value = value[:32]
            while value and cr.text_extents(value + '…').x_advance > width:
                value = value[:-1]
            value += '…'
        cr.move_to(x - cr.text_extents(value).x_advance if right else x, y)
        cr.text_path(value)
        color(cr, surface, .65); cr.set_line_width(2.4); cr.stroke_preserve()
        color(cr, fg); cr.fill()

    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)

    # Left hero column: glowing scalloped aura + weather icon + expressive temp + feels-like pill
    color(cr, accent, .14); flower(cr, 48, 46, 42, 10, .18)
    color(cr, accent, .26); cr.set_line_width(1.4); cr.arc(48, 46, 37, 0, math.tau); cr.stroke()
    cr.save(); cr.translate(48, 46); cr.scale(.64, .64)
    weather_icon(cr, 0, 0, kind, day, accent, fg)
    cr.restore()

    title(degrees(data.get('temperature')), 6, 138, 56, 104)

    feels_txt = 'Feels ' + degrees(data.get('apparent'))
    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(10.5)
    fw = min(102, cr.text_extents(feels_txt).x_advance + 14)
    color(cr, accent, .14); rounded(cr, 6, 148, fw, 19, 9.5); cr.fill()
    color(cr, accent, .26); cr.set_line_width(1); rounded(cr, 6, 148, fw, 19, 9.5); cr.stroke()
    text(cr, feels_txt, 6 + fw / 2, 161, 10.5, fg, center=True)

    # Right header: city, condition & crisp high/low range
    title(data.get('city', 'Weather'), 294, 27, 21, 184, True)
    hi, lo = degrees(data.get('high')), degrees(data.get('low'))
    detail = f"{description}  ·  ↑{hi} ↓{lo}" if data else description
    cr.select_font_face('Google Sans'); cr.set_font_size(11.5)
    tw = cr.text_extents(detail).x_advance
    if tw > 184:
        detail = f"{description}  ↑{hi} ↓{lo}"
        tw = cr.text_extents(detail).x_advance
    text(cr, detail, max(110, 294 - tw), 46, 11.5, muted)

    # Subtle separator rule under header
    color(cr, accent, .20); cr.set_line_width(1)
    cr.move_to(116, 56); cr.line_to(294, 56); cr.stroke()

    # Hourly forecast strip with smooth Bezier temperature sparkline
    count = 5 if panel else 4
    hours = data.get('hourly', [])[:count]
    step = 180 / count
    temps = [h.get('temperature') for h in hours if h.get('temperature') is not None]
    t_min = min(temps) if temps else 0
    t_max = max(temps) if temps else 1
    t_span = max(1.0, t_max - t_min)

    pts = []
    for i, hour in enumerate(hours):
        x = 115 + (i + .5) * step
        temp_v = hour.get('temperature')
        norm = 0.5 if temp_v is None else (temp_v - t_min) / t_span
        py = 104 - norm * 14
        pts.append((x, py))

        # Active "Now" capsule (and subtle slot capsules in panel mode)
        if i == 0 or panel:
            color(cr, accent, .17 if i == 0 else .065)
            rounded(cr, x - step / 2 + 2.5, 64, step - 5, 103, 14); cr.fill()
            if i == 0:
                color(cr, accent, .32); cr.set_line_width(1)
                rounded(cr, x - step / 2 + 2.5, 64, step - 5, 103, 14); cr.stroke()

        text(cr, degrees(temp_v), x, 82, 12.5, fg if i == 0 else muted, center=True)

        symbol, _ = weather_condition(hour.get('code'), hour.get('day', True))
        cr.save(); cr.translate(x, 127); cr.scale(.23, .23)
        weather_icon(cr, 0, 0, symbol, hour.get('day', True), accent, fg)
        cr.restore()

        rain = hour.get('rain')
        time_lbl = hour['time'][11:16]
        if rain is not None and rain >= 15:
            text(cr, f'{round(rain)}%', x, 148, 8.5, accent, center=True)
        text(cr, time_lbl, x, 161, 9.5, accent if i == 0 else muted, center=True)

    # Draw smooth connecting temperature trend sparkline across hourly slots
    if len(pts) >= 2:
        cr.new_path()
        cr.move_to(*pts[0])
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            mx = (x0 + x1) / 2
            cr.curve_to(mx, y0, mx, y1, x1, y1)
        color(cr, accent, .72); cr.set_line_width(2); cr.stroke()
        for idx, (px, py) in enumerate(pts):
            color(cr, surface); cr.arc(px, py, 3.6, 0, math.tau); cr.fill()
            color(cr, accent if idx == 0 else fg, .95); cr.arc(px, py, 2.3, 0, math.tau); cr.fill()

    if data and not hours:
        text(cr, 'Hourly forecast unavailable', 206, 118, 11, muted, center=True)

    if panel and data:
        humidity = data.get('humidity')
        rain = next(iter(data.get('hourly', ())), {}).get('rain')
        info = [
            ('Wind', f"{data['wind']:.1f} m/s" if data.get('wind') is not None else '—'),
            ('Humidity', f'{humidity:.0f}%' if humidity is not None else '—'),
            ('Precip · 1h', f'{rain:.0f}%' if rain is not None else '—'),
        ]
        for i, (name, value) in enumerate(info):
            bx = 6 + i * 97
            color(cr, raised, .96); rounded(cr, bx, 178, 92, 42, 14); cr.fill()
            color(cr, accent, .18); cr.set_line_width(1); rounded(cr, bx, 178, 92, 42, 14); cr.stroke()
            text(cr, name, bx + 46, 193, 9, muted, center=True)
            text(cr, value, bx + 46, 211, 13, accent, center=True)

    credit = 'Offline · last reading' if offline and data else 'Open-Meteo'
    text(cr, credit, 150, 234 if panel else 184, 8, muted, center=True)
    cr.restore()


class Surface:
    def __init__(self,app,name,monitor,editing=False,lock=False):
        self.lock=lock
        self.app=app;self.name=name;self.monitor=monitor;self.editing=editing;self.selected=None;self.drag=None
        self.items=[layouts.fit(item,(monitor.get_geometry().width,monitor.get_geometry().height)) for item in (lock_layout.items(name,(monitor.get_geometry().width,monitor.get_geometry().height)) if lock else app.layout.get(name,[]))]
        self.wallpaper=None
        if editing:
            for path in (WALLPAPER_STATE/'current.png',DEFAULT_WALLPAPER):
                try:self.wallpaper=cairo.ImageSurface.create_from_png(str(path));break
                except (OSError,cairo.Error):pass
        win=Gtk.Window(title=('Let lock editor' if lock else 'Let desktop editor') if editing else 'Let widgets');self.window=win
        win.set_decorated(False);win.set_app_paintable(True)
        visual=win.get_screen().get_rgba_visual()
        if visual:win.set_visual(visual)
        Layer.init_for_window(win);Layer.set_monitor(win,monitor)
        Layer.set_namespace(win,'homelet-widget-editor' if editing else 'homelet-desktop-widgets')
        Layer.set_layer(win,Layer.Layer.OVERLAY if editing else Layer.Layer.BOTTOM)
        Layer.set_keyboard_mode(win,Layer.KeyboardMode.EXCLUSIVE if editing else Layer.KeyboardMode.NONE)
        Layer.set_exclusive_zone(win,-1)
        for edge in (Layer.Edge.TOP,Layer.Edge.BOTTOM,Layer.Edge.LEFT,Layer.Edge.RIGHT):Layer.set_anchor(win,edge,True)
        overlay=Gtk.Overlay();win.add(overlay)
        area=Gtk.DrawingArea();self.area=area;overlay.add(area);area.connect('draw',self.draw)
        if editing:
            typing_sound.attach_window(win)
            area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK)
            area.connect('button-press-event',self.press);area.connect('motion-notify-event',self.motion);area.connect('button-release-event',self.release)
            win.connect('key-press-event',self.key)
            toolbar=Gtk.Box(spacing=8);toolbar.set_halign(Gtk.Align.CENTER);toolbar.set_valign(Gtk.Align.START)
            toolbar.set_margin_top(58);toolbar.set_border_width(12);toolbar.get_style_context().add_class('editor-toolbar')
            overlay.add_overlay(toolbar)
            toolbar.pack_start(Gtk.Label(label=('Lock · ' if lock else 'Desktop · ')+name),False,False,0)
            choices=Gtk.ComboBoxText()
            for kind,(label,_,_) in (layouts.ALL_SPECS if lock else layouts.SPECS).items():choices.append(kind,label)
            choices.set_active(0);toolbar.pack_start(choices,False,False,0)
            motion=Gtk.Button(label='Animation · select a shape');self.motion_button=motion
            motion.connect('clicked',self.toggle_animation)
            toolbar.pack_start(motion,False,False,0)
            if not lock:
                for glyph,delta in [('⟲',-15),('⟳',15)]:
                    rotate=Gtk.Button(label=glyph)
                    rotate.set_tooltip_text(f'Rotate selected widget {delta:+d}°')
                    rotate.connect('clicked',lambda _,d=delta:self.rotate(d))
                    toolbar.pack_start(rotate,False,False,0)
            for label,callback in [('Add',lambda *_:self.add(choices.get_active_id())),
                                   ('Remove',self.remove),('Cancel',lambda *_:app.end_edit(False)),('Save',lambda *_:app.end_edit(True))]:
                b=Gtk.Button(label=label);b.connect('clicked',callback);toolbar.pack_start(b,False,False,0)
            hint=Gtk.Label(label='Drag to move · lower-right handle to scale · [ / ] rotate · Delete to remove · Esc to cancel')
            hint.set_halign(Gtk.Align.CENTER);hint.set_valign(Gtk.Align.END);hint.set_margin_bottom(24)
            hint.get_style_context().add_class('editor-toolbar');overlay.add_overlay(hint)
        else:
            win.set_accept_focus(False)
            win.connect('realize',lambda w:w.get_window().input_shape_combine_region(cairo.Region(),0,0))
        win.show_all()

    def size(self):
        geometry=self.monitor.get_geometry()
        return geometry.width,geometry.height

    def rect(self,item):
        fitted=layouts.fit(item,self.size())
        return tuple(fitted[k]*size for k,size in zip(('x','y','w','h'),self.size()*2))

    def add(self,kind):
        if len(self.items)>=32 or (kind=='password' and any(i['kind']=='password' for i in self.items)):return
        w,h=self.size()
        size=layouts.ALL_SPECS[kind][1:]
        item=layouts.normalize({'id':uuid.uuid4().hex,'kind':kind,'x':.12+.025*len(self.items),'y':.2+.025*len(self.items),'w':size[0]/w,'h':size[1]/h})
        item=layouts.fit(item,self.size());self.items.append(item);self.selected=item['id'];self.area.queue_draw();self.app.sync_data();self.update_motion_label()

    def toggle_animation(self,*_):
        item=next((i for i in self.items if i['id']==self.selected),None)
        if item and item['kind'] in LIVE_KINDS|STATIC_KINDS:
            item['animated']=not item.get('animated',item['kind'] in LIVE_KINDS)
            self.area.queue_draw();self.app.sync_data();self.update_motion_label()

    def update_motion_label(self):
        item=next((i for i in self.items if i['id']==self.selected),None)
        enabled=bool(item and item['kind'] in LIVE_KINDS|STATIC_KINDS)
        self.motion_button.set_sensitive(enabled)
        self.motion_button.set_label(('Animation · On' if item.get('animated',item['kind'] in LIVE_KINDS) else 'Animation · Off') if enabled else 'Animation · select a shape')

    def remove(self,*_):
        if self.lock and any(i['id']==self.selected and i['kind']=='password' for i in self.items):return
        self.items[:]=[item for item in self.items if item['id']!=self.selected]
        self.selected=None;self.area.queue_draw();self.app.sync_data()

    def rotate(self,delta):
        item=next((i for i in self.items if i['id']==self.selected),None)
        if item is None:return
        item['rotation']=round((item.get('rotation',0)+delta)%360,1)
        self.area.queue_draw()

    def press(self,area,event):
        if event.button!=1:return False
        self.selected=None
        for item in reversed(self.ordered_items()):
            x,y,w,h=self.rect(item)
            if x<=event.x<=x+w and y<=event.y<=y+h:
                item.update(layouts.fit(item,self.size()));self.selected=item['id'];self.drag=(item,event.x,event.y,dict(item),event.x>x+w-24 and event.y>y+h-24);break
        self.update_motion_label()
        area.queue_draw();return True

    def motion(self,area,event):
        if not self.drag:return False
        item,sx,sy,old,resize=self.drag;w,h=area.get_allocated_width(),area.get_allocated_height()
        dx,dy=(event.x-sx)/w,(event.y-sy)/h
        if resize:
            item.update(layouts.resize(old,(w,h),event.x-sx,event.y-sy))
        else:
            item['x']=max(0,min(1-item['w'],old['x']+dx));item['y']=max(0,min(1-item['h'],old['y']+dy))
        area.queue_draw();return True

    def release(self,*_):self.drag=None;return True

    def key(self,win,event):
        if event.keyval==Gdk.KEY_Escape:self.app.end_edit(False);return True
        if event.keyval in (Gdk.KEY_Delete,Gdk.KEY_BackSpace):self.remove();return True
        if event.keyval==Gdk.KEY_bracketleft:self.rotate(-15);return True
        if event.keyval==Gdk.KEY_bracketright:self.rotate(15);return True
        return False

    def ordered_items(self):
        return sorted(self.items,key=lambda i:2 if i['kind']=='password' else int(i['kind'] in layouts.LOCK_SPECS)) if self.lock else self.items

    def draw(self,area,cr):
        cr.set_operator(cairo.OPERATOR_SOURCE);cr.set_source_rgba(0,0,0,.4 if self.editing else 0);cr.paint();cr.set_operator(cairo.OPERATOR_OVER)
        if self.editing and self.wallpaper:
            width,height=self.size();factor=max(width/self.wallpaper.get_width(),height/self.wallpaper.get_height())
            cr.save();cr.translate((width-self.wallpaper.get_width()*factor)/2,(height-self.wallpaper.get_height()*factor)/2)
            cr.scale(factor,factor);cr.set_source_surface(self.wallpaper);cr.paint();cr.restore()
            cr.set_source_rgba(0,0,0,.2);cr.paint()
        for item in self.ordered_items():
            x,y,w,h=self.rect(item)
            angle=0 if self.lock else math.radians(item.get('rotation',0))
            cr.save()
            if angle:
                cx,cy=x+w/2,y+h/2
                cr.translate(cx,cy);cr.rotate(angle);cr.translate(-cx,-cy)
            cr.rectangle(x,y,w,h);cr.clip()
            _,bw,bh=layouts.ALL_SPECS[item['kind']]
            cr.translate(x,y);cr.scale(w/bw,h/bh)
            self.draw_item(cr,bw,bh,item)
            cr.restore()
            if self.editing and item['id']==self.selected:
                cr.save()
                if angle:
                    cx,cy=x+w/2,y+h/2
                    cr.translate(cx,cy);cr.rotate(angle);cr.translate(-cx,-cy)
                color(cr,self.app.colors[3]);cr.set_line_width(2);rounded(cr,x+1,y+1,w-2,h-2,28);cr.stroke()
                rounded(cr,x+w-19,y+h-19,15,15,5);cr.fill()
                cr.restore()
        return False

    def draw_item(self,cr,w,h,item):
        kind=item['kind']
        if kind=='clock':self.draw_clock(cr,w,h,dt.datetime.now())
        elif kind=='analog_clock':self.draw_analog_clock(cr,w,h,dt.datetime.now())
        elif kind=='gpu_temperature':self.draw_gpu_temperature(cr,w,h)
        elif kind=='weather':self.draw_weather(cr,w,h)
        elif kind in FAMILIES or kind=='calendar':self.draw_information(cr,w,h,kind)
        elif kind=='visualizer':self.draw_audio(cr,w,h)
        elif kind in LIVE_KINDS|STATIC_KINDS:self.draw_live(cr,w,h,item)
        elif kind in layouts.LOCK_SPECS:self.draw_lock_element(cr,w,h,kind)
        else:self.draw_metric(cr,w,h,kind)

    def draw_lock_element(self,cr,w,h,kind):
        if kind=='password':
            color(cr,self.app.colors[1]);rounded(cr,2,2,w-4,h-4,28);cr.fill_preserve()
            color(cr,self.app.colors[3]);cr.set_line_width(2);cr.stroke()
            text(cr,'Password',w/2,h/2+7,20,self.app.colors[4],center=True)
        else:
            value={'date':dt.datetime.now().strftime('%A, %d %B'),
                   'user':getpass.getuser()+' · EN / RU','hint':'Enter to unlock'}[kind]
            text(cr,value,w/2,h/2+5,16 if kind=='date' else 12,self.app.colors[5],center=True)

    def draw_clock(self, cr, w, h, now):
        _, surface, _, accent, fg, muted = self.app.colors

        def tint(target, amount):
            channels = (round(int(accent[i:i+2], 16)*(1-amount) + int(target[i:i+2], 16)*amount)
                        for i in (1, 3, 5))
            return '#%02x%02x%02x' % tuple(channels)

        shades = (tint(surface, .09), tint(fg, .24), fg, tint(surface, .38))
        show_date = not getattr(self, 'lock', False)
        face_height = h - 30 if show_date else h
        scale = min(w / 210, face_height / 236)
        cr.save()
        # Isolate OPERATOR_CLEAR cutouts so previews and wallpapers underneath remain intact.
        cr.push_group()
        cr.translate(w/2, face_height/2)
        cr.scale(scale, scale)
        # Paint left to right, minutes over hours, with clean transparent separation.
        digits = now.strftime('%H%M')
        for i, (digit, shade) in enumerate(zip(digits, shades)):
            row, col = divmod(i, 2)
            offset = 34 if digit == '1' else 42.5
            cr.save()
            cr.translate(offset if col else -offset, 48 if row else -50)
            bubble_digit(cr, digit, shade, gap=6.0)
            bubble_digit(cr, digit, shade, gap=0.0)
            cr.restore()
        cr.pop_group_to_source()
        cr.paint()
        cr.restore()
        if show_date:
            text(cr, now.strftime('%a, %d %b'), w/2, h-15, 12, muted, center=True)

    def draw_gpu_temperature(self, cr, w, h):
        accent, fg, muted = self.app.colors[3:6]
        data = self.app.metric_data.get('gpu_temperature', {})
        amount = self.app.metric_fraction('gpu_temperature')
        cr.save(); cr.translate(w/2, 125); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(41):
            cr.save(); cr.rotate((i/40-.5)*math.pi)
            active = amount is not None and i/40 <= amount
            color(cr, accent if active else muted, 1 if active else .28)
            cr.set_line_width(6 if i%10 == 0 else 4)
            cr.move_to(0, -94); cr.line_to(0, -114 if not i%10 else -106); cr.stroke()
            cr.restore()
        if amount is not None:
            cr.save(); cr.rotate((amount-.5)*math.pi)
            color(cr, fg); cr.arc(0,-83, 5,0,math.tau); cr.fill(); cr.restore()
        text(cr, 'GPU  /  °C', 0, -39, 12, muted, center=True)
        fitted_text(cr, data.get('value','—'), 0, 14, 55, fg, 142, center=True)
        text(cr, '0', -102, 20, 11, muted, center=True)
        text(cr, '100', 102, 20, 11, muted, center=True)
        fitted_text(cr, data.get('detail', 'Waiting for sensor'), 0, 46, 13, accent, w-30, center=True)
        cr.restore()

    def draw_analog_clock(self, cr, w, h, now):
        surface, raised, accent, fg, muted = self.app.colors[1:]
        cr.save(); cr.translate(w/2, h/2)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        # Twelve-lobe Material You scalloped dial with soft translucent depth (transparent corners)
        for i in range(361):
            angle = math.radians(i)
            radius = 115 + 5.5*math.cos(12*angle)
            cr.line_to(radius*math.sin(angle), -radius*math.cos(angle))
        cr.close_path()
        color(cr, surface, .26); cr.fill_preserve()
        color(cr, accent, .92); cr.set_line_width(4.5); cr.stroke()

        # Subtle precision inner ring
        color(cr, accent, .24); cr.set_line_width(1.2)
        cr.arc(0, 0, 104, 0, math.tau); cr.stroke()

        # 60 calibrated ticks + tapered pill hour indices + bold cardinal numerals
        for i in range(60):
            angle = math.tau*i/60
            sa, ca = math.sin(angle), -math.cos(angle)
            if i % 15 == 0:
                cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(24)
                val = str(i//5 or 12)
                ext = cr.text_extents(val)
                tx = 85*sa - ext.width/2 - ext.x_bearing
                ty = 85*ca + ext.height/2
                cr.move_to(tx, ty); cr.text_path(val)
                color(cr, surface, .75); cr.set_line_width(3); cr.stroke_preserve()
                color(cr, fg); cr.fill()
            elif i % 5 == 0:
                cr.save(); cr.rotate(angle)
                color(cr, accent, .95); cr.set_line_width(4.2)
                cr.move_to(0, -90); cr.line_to(0, -100); cr.stroke()
                cr.restore()
            else:
                color(cr, muted, .55)
                cr.arc(97*sa, 97*ca, 1.3, 0, math.tau); cr.fill()

        # Refined date pill tucked inside the lower dial
        date_txt = now.strftime('%a %d').upper()
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10)
        dw = cr.text_extents(date_txt).x_advance + 14
        color(cr, accent, .16); rounded(cr, -dw/2, 34, dw, 18, 9); cr.fill()
        color(cr, accent, .36); cr.set_line_width(1); rounded(cr, -dw/2, 34, dw, 18, 9); cr.stroke()
        text(cr, date_txt, 0, 46.5, 10, accent, center=True)

        # Layered sculpted hands (broad capsule hour hand with bright spine + slender minute hand)
        hour_turn = (now.hour % 12 + now.minute / 60) / 12
        min_turn = now.minute / 60

        cr.save(); cr.rotate(math.tau * hour_turn)
        cr.move_to(0, 10); cr.line_to(0, -54)
        color(cr, surface, .82); cr.set_line_width(20); cr.stroke_preserve()
        color(cr, accent); cr.set_line_width(15); cr.stroke()
        cr.move_to(0, -10); cr.line_to(0, -45)
        color(cr, fg, .45); cr.set_line_width(3.5); cr.stroke()
        cr.restore()

        cr.save(); cr.rotate(math.tau * min_turn)
        cr.move_to(0, 12); cr.line_to(0, -82)
        color(cr, surface, .82); cr.set_line_width(13); cr.stroke_preserve()
        color(cr, fg); cr.set_line_width(8.5); cr.stroke()
        cr.move_to(0, -64); cr.line_to(0, -78)
        color(cr, accent); cr.set_line_width(3.2); cr.stroke()
        cr.restore()

        # Layered center pivot medallion
        color(cr, surface); cr.arc(0, 0, 11.5, 0, math.tau); cr.fill()
        color(cr, accent); cr.arc(0, 0, 7, 0, math.tau); cr.fill()
        color(cr, fg); cr.arc(0, 0, 2.6, 0, math.tau); cr.fill()
        cr.restore()

    def draw_weather(self,cr,w,h):
        weather_face(cr, self.app.weather_data, self.app.colors, self.app.weather_offline)

    def draw_github_activity(self, cr, w, h, activity, commits):
        accent, fg, muted = self.app.colors[3:6]
        username = activity.get('username') or commits.get('username')
        fitted_text(cr, '@' + username if username else 'GitHub', 14, 50, 20, fg, w-260)
        if activity.get('days'):
            text(cr, f"{activity['streak']}d streak   ·   {activity['best']}d best", w-205, 48, 14, accent)
        today = dt.date.today()
        start = today - dt.timedelta(days=today.weekday() + 7*52)
        step = (w-28)/53
        if activity.get('days'):
            for week in range(53):
                for day in range(7):
                    date = start + dt.timedelta(days=week*7+day)
                    if date > today:
                        continue
                    level = activity['days'].get(date.isoformat())
                    color(cr, accent, .13 if not level else .3+.175*level)
                    rounded(cr, 14+week*step, 66+day*11, step-2.5, 8, 2)
                    if level is None:
                        cr.set_line_width(.8);cr.stroke()
                    else:
                        cr.fill()
            text(cr, f"{activity['active_days']} active days / last 30", 14, 158, 12, fg)
            text(cr, 'Cached contributions' if activity.get('stale') else 'Past year · contributions', 320, 158, 10, muted)
        else:
            fitted_text(cr, activity.get('error', 'Loading contribution calendar…'), 14, 110, 13, muted, w-28)
        text(cr, 'RECENT COMMITS', 14, 192, 11, muted)
        rows = commits.get('rows')
        if rows is None:
            fitted_text(cr, commits.get('error', 'Loading public commits…'), 14, 235, 13, muted, w-28)
        elif not rows:
            text(cr, 'No public commits found', 14, 235, 14, muted)
        else:
            for index, row in enumerate(rows[:5]):
                y = 218 + index*48
                color(cr, accent, .35)
                if index < min(4, len(rows)-1):
                    cr.set_line_width(1);cr.move_to(21,y+3);cr.line_to(21,y+43);cr.stroke()
                color(cr, accent);cr.arc(21,y-4,4,0,math.tau);cr.fill()
                # Ellipsis preserves readable text size even for long commit subjects.
                value = ' '.join(str(row.get('title', '')).split())
                cr.select_font_face('Google Sans');cr.set_font_size(14)
                if cr.text_extents(value).width > w-58:
                    while value and cr.text_extents(value+'…').width > w-58:
                        value = value[:-1]
                    value += '…'
                text(cr, value, 38, y, 14, fg)
                detail = f"{row.get('repo', '')} · {row.get('sha', '')} · {row.get('date', '')}"
                fitted_text(cr, detail, 38, y+18, 11, muted, w-58)
        text(cr, 'Cached · offline' if commits.get('stale') else 'Public authored commits · refreshed every 10 min', 14, h-12, 10, muted)

    def draw_music_player(self, cr, w, h, data):
        surface, raised, accent, fg, muted = self.app.colors[1:]
        playing = data.get('status') == 'playing'
        length, position = data.get('length'), data.get('position')
        progress = min(1.0, max(0.0, position / length)) if (length and position is not None) else 0.0

        # Left: radial progress halo + 12-petal scalloped artwork medallion (or grooved vinyl)
        cx, cy = 80, 87
        cr.save(); cr.translate(cx, cy)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        # Subtle outer progress track halo around sleeve
        color(cr, muted, .22); cr.set_line_width(3)
        cr.arc(0, 0, 72, 0, math.tau); cr.stroke()
        if progress > 0:
            color(cr, accent, .9); cr.set_line_width(3.4)
            cr.arc(0, 0, 72, -math.pi/2, -math.pi/2 + math.tau * progress); cr.stroke()

        # 12-petal scalloped sleeve clip
        for i in range(241):
            angle = i*math.tau/240
            radius = 62 + 3.6*math.cos(12*angle)
            cr.line_to(radius*math.cos(angle), radius*math.sin(angle))
        cr.close_path()
        color(cr, surface, .6); cr.fill_preserve()
        color(cr, accent, .95); cr.set_line_width(3.5); cr.stroke_preserve(); cr.clip()

        cover = data.get('cover')
        if cover:
            cw, ch = cover.get_width(), cover.get_height()
            scale = 136/min(cw, ch)
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(cr, cover, -cw/2, -ch/2); cr.paint()
            # Subtle specular rim sheen across top of cover
            cr.identity_matrix()
        else:
            # Sculpted grooved vinyl disc with diagonal light sheen & palette center label
            color(cr, surface, .92); cr.arc(0, 0, 66, 0, math.tau); cr.fill()
            for radius in range(28, 63, 6):
                color(cr, muted, .36 if radius % 12 else .52); cr.set_line_width(1.6)
                cr.arc(0, 0, radius, 0, math.tau); cr.stroke()
            # Subtle diagonal vinyl light catch
            color(cr, fg, .10); cr.set_line_width(12)
            cr.arc(0, 0, 44, -math.pi*.85, -math.pi*.55); cr.stroke()
            cr.arc(0, 0, 44, math.pi*.15, math.pi*.45); cr.stroke()
            color(cr, accent); cr.arc(0, 0, 22, 0, math.tau); cr.fill()
            color(cr, surface); cr.arc(0, 0, 17, 0, math.tau); cr.set_line_width(1.4); cr.stroke()
            color(cr, surface); cr.arc(0, 0, 5.5, 0, math.tau); cr.fill()
        cr.restore()

        # Small floating play/pause status medallion docked at bottom-right of sleeve
        bx, by = cx + 45, cy + 45
        color(cr, surface); cr.arc(bx, by, 14.5, 0, math.tau); cr.fill()
        color(cr, accent); cr.arc(bx, by, 12.2, 0, math.tau); cr.fill()
        color(cr, surface)
        if playing:
            # Pause bars when actively playing
            rounded(cr, bx - 4.5, by - 4.8, 3.2, 9.6, 1.4); cr.fill()
            rounded(cr, bx + 1.3, by - 4.8, 3.2, 9.6, 1.4); cr.fill()
        else:
            cr.move_to(bx - 3.5, by - 5.2); cr.line_to(bx + 5.5, by); cr.line_to(bx - 3.5, by + 5.2); cr.close_path(); cr.fill()

        # Right: metadata, status pill, waveform visualizer & Serpantinum wavy scrubber
        cr.save(); cr.translate(168, 0)
        width = w - 182
        status_label = {'playing': 'NOW PLAYING', 'paused': 'PAUSED'}.get(data.get('status'), 'MUSIC PLAYER')
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        pill_w = cr.text_extents(status_label).x_advance + 22
        color(cr, accent, .18 if playing else .10); rounded(cr, 0, 14, pill_w, 20, 10); cr.fill()
        color(cr, accent, .95 if playing else .5); cr.arc(10, 24, 3.2, 0, math.tau); cr.fill()
        text(cr, status_label, 18, 27.5, 9.5, accent)

        # 5-bar stylized audio pulse indicator on top-right
        for i, size in enumerate((8, 17, 11, 20, 9)):
            bar_h = size if playing else 4
            color(cr, accent, .92 if playing else .38)
            rounded(cr, width - 38 + 8 * i, 24 - bar_h / 2, 4.2, bar_h, 2.1); cr.fill()

        # Expressive bold Track Title + Artist
        track_title = data.get('title') or data.get('instance') or 'Nothing playing'
        track_artist = data.get('artist') or data.get('error') or data.get('instance') or 'MPRIS'
        for y, value, size, shade, bold in ((68, track_title, 22, fg, True),
                                            (93, track_artist, 14, muted, False)):
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL,
                                cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(size)
            if cr.text_extents(value).width > width:
                while value and cr.text_extents(value + '…').width > width:
                    value = value[:-1]
                value += '…'
            cr.move_to(0, y); cr.text_path(value)
            color(cr, surface, .65); cr.set_line_width(2.2); cr.stroke_preserve()
            color(cr, shade); cr.fill()

        # Serpantinum-inspired smooth wavy progress bar + glowing circular thumb orb
        bar_y = 123
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        color(cr, muted, .32); cr.set_line_width(4)
        cr.move_to(0, bar_y); cr.line_to(width, bar_y); cr.stroke()
        if length and position is not None:
            end = round(width * progress)
            cr.new_path()
            for i in range(end + 1):
                wy = bar_y + (4.2 * math.sin(i * .24) if playing else 0)
                if i:
                    cr.line_to(i, wy)
                else:
                    cr.move_to(i, wy)
            color(cr, accent); cr.set_line_width(4.2); cr.stroke()
            # Glowing circular scrub handle
            ty = bar_y + (4.2 * math.sin(end * .24) if playing else 0)
            color(cr, surface); cr.arc(end, ty, 7.5, 0, math.tau); cr.fill()
            color(cr, accent); cr.arc(end, ty, 5.2, 0, math.tau); cr.fill()
            color(cr, fg); cr.arc(end, ty, 2.0, 0, math.tau); cr.fill()

        def stamp(value):
            return '—' if value is None else f'{int(value)//60}:{int(value)%60:02}'
        text(cr, stamp(position), 0, 152, 11.5, fg if playing else muted)
        end_lbl = stamp(length)
        cr.select_font_face('Google Sans'); cr.set_font_size(11.5)
        text(cr, end_lbl, width - cr.text_extents(end_lbl).x_advance, 152, 11.5, muted)
        cr.restore()

    def draw_system_uptime(self, cr, w, h, data):
        accent, fg, muted = self.app.colors[3:6]
        seconds = data.get('seconds')
        if seconds is None:
            values = ['—']*3
            detail = 'Waiting for system uptime'
        else:
            minutes = int(seconds)//60
            values = [str(minutes//1440), f'{minutes//60%24:02}', f'{minutes%60:02}']
            boot = dt.datetime.now() - dt.timedelta(seconds=seconds)
            detail = boot.strftime('Booted %d %b  ·  %H:%M')
        cr.save()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        # A 24-petal dial counts complete hours of this uptime day.
        for i in range(24):
            cr.save(); cr.translate(71, 78); cr.rotate(i*math.tau/24)
            color(cr, accent, 1 if seconds is not None and i < int(seconds//3600)%24 else .28)
            cr.set_line_width(6); cr.move_to(0,-48); cr.line_to(0, -61 if not i%6 else -56); cr.stroke()
            cr.restore()
        fitted_text(cr, values[0], 71, 84, 38, fg, 76, center=True)
        text(cr, 'DAY' if values[0]=='1' else 'DAYS', 71, 103, 10, muted, center=True)
        text(cr, 'SYSTEM UPTIME', 153, 36, 12, accent)
        for index, (label, value) in enumerate(zip(('HOURS','MINUTES'), values[1:])):
            x = 187 + index*92
            fitted_text(cr, value, x, 89, 51, fg, 75, center=True)
            text(cr, label, x, 106, 10, muted, center=True)
        for y in (65, 81):
            color(cr, accent); cr.arc(233, y, 3, 0, math.tau); cr.fill()
        fitted_text(cr, detail, 153, 135, 13, muted, w-162)
        cr.restore()

    def draw_network_graph(self, cr, w, h, data):
        from server_status import format_rate
        accent, fg, muted = self.app.colors[3:6]
        history = data.get('history', {})
        peak = max([1] + [n for key in ('rx', 'tx') for n in history.get(key, []) if n is not None])
        mid = 118
        cr.save()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        # A shared zero line: download grows up, upload down. Dots mark missing samples.
        for i in range(40):
            x = 16 + i*(w-32)/39
            color(cr, muted, .48)
            cr.arc(x, mid, 1.4, 0, math.tau); cr.fill()
        for col, (key, name, shade, sign) in enumerate((('rx','DOWNLOAD',accent,-1), ('tx','UPLOAD',fg,1))):
            x = 14 + col*w/2
            cr.save(); cr.translate(x+10, 19); cr.scale(1, -sign)
            color(cr, shade); cr.set_line_width(3)
            cr.move_to(0,-7); cr.line_to(0,7)
            cr.move_to(-6,1); cr.line_to(0,7); cr.line_to(6,1); cr.stroke(); cr.restore()
            text(cr, name, x+28, 23, 11, muted)
            rate = data.get(key)
            fitted_text(cr, format_rate(rate) if rate is not None else '—', x, 55, 27, shade, w/2-26)
            samples = history.get(key, [])[-40:]
            for i, rate in enumerate(samples, 40-len(samples)):
                if rate is None:
                    continue
                px = 16 + i*(w-32)/39
                length = 1 + 44*rate/peak
                color(cr, shade, .3+.7*i/39)
                cr.set_line_width(5.5)
                cr.move_to(px, mid+sign*6); cr.line_to(px, mid+sign*(6+length)); cr.stroke()
        text(cr, 'NETWORK  /  ALL INTERFACES', 14, h-10, 10, muted)
        text(cr, '40 SAMPLES' if history else 'WAITING', w-83, h-10, 10, accent)
        cr.restore()

    def draw_information(self,cr,w,h,kind):
        import calendar
        from widget_feeds import FAMILIES, number
        import server_status as server
        accent,fg,muted=self.app.colors[3:6]
        feed=getattr(self.app,'feeds',None)
        data=feed.data.get(FAMILIES.get(kind),{}) if feed else {}
        if kind == 'music_player':
            return self.draw_music_player(cr, w, h, data)
        if kind == 'system_uptime':
            return self.draw_system_uptime(cr, w, h, data)
        if kind == 'network_graph':
            return self.draw_network_graph(cr, w, h, data)
        title=layouts.SPECS[kind][0]
        fitted_text(cr,title.upper(),14,23,11,muted,w-28)
        if kind=='calendar':
            now=dt.date.today()
            text(cr,now.strftime('%B'),14,62,32,fg)
            text(cr,str(now.year),w-50,60,13,muted)
            for i,day in enumerate(('M','T','W','T','F','S','S')):
                text(cr,day,28+i*38,91,10,muted,center=True)
            weeks=calendar.Calendar().monthdayscalendar(now.year,now.month)
            for row,week in enumerate(weeks):
                for col,day in enumerate(week):
                    if not day:continue
                    x,y=28+col*38,117+row*27
                    if day==now.day:
                        color(cr,accent);cr.arc(x,y-5,13,0,math.tau);cr.fill()
                    text(cr,str(day),x,y,13,self.app.colors[1] if day==now.day else fg,center=True)
            return
        if kind == 'github_activity':
            self.draw_github_activity(cr, w, h, data, feed.data.get('commits', {}) if feed else {})
            return
        if not data or data.get('error'):
            text(cr,'—',14,h*.53,46,fg)
            fitted_text(cr,data.get('error','Waiting for data'),14,h-22,12,muted,w-28)
            return
        if kind == 'app_activity':
            from app_activity import duration
            from activity_apps import pixbuf
            from activity_chart import hour_column
            text(cr, duration(data['total']), 14, 70, 40, accent)
            text(cr, 'Today' if data['enabled'] else 'Paused', w-72, 64, 15, muted)
            step = (w-28)/24
            for i, seconds in enumerate(data['bars']):
                hour_column(cr, 14+i*step, 200, step, seconds, accent)
                if not i % 3:
                    text(cr, f'{i:02}:00', 14+i*step, 216, 12, muted)
            if not data['apps']:
                fitted_text(cr, 'No focus time yet' if data['enabled'] else 'Resume in Settings → App activity', 14, 258, 16, fg, w-28)
            for i, (raw, amount) in enumerate(data['apps'][:4]):
                name, icon = data.get('metadata', {}).get(raw, (raw, None))
                image = pixbuf(icon, 48) if icon else None
                y = 252 + i*37
                if image:
                    cr.save()
                    cr.translate(14, y-18)
                    cr.scale(26/image.get_width(), 26/image.get_height())
                    Gdk.cairo_set_source_pixbuf(cr, image, 0, 0); cr.paint()
                    cr.restore()
                fitted_text(cr, name, 50, y, 16, fg, 164)
                color(cr, accent, .22); rounded(cr, 224, y-10, 155, 9, 4); cr.fill()
                color(cr, accent); rounded(cr, 224, y-10, max(5,155*amount/data['total']), 9, 4); cr.fill()
                text(cr, duration(amount), 394, y, 15, muted)
            return
        if kind == 'github_streak':
            fitted_text(cr,'@'+data['username'],14,49,17,fg,w-28)
            text(cr,str(data['streak']),14,120,68,accent)
            text(cr,'day streak',14,146,17,fg)
            fitted_text(cr,'Cached · offline' if data.get('stale') else f"{data['active_days']} active days in the last month",14,180,11,muted,w-28)
            return
        if kind=='uptime':
            seconds=number(data.get('seconds'))
            value=server.format_duration(seconds) if seconds is not None else '—'
            fitted_text(cr,value,14,92,42,fg,w-28)
            text(cr,'Since this system booted',14,127,12,muted)
            return
        if kind in ('network','server_network'):
            network=data.get('network') or {} if kind=='server_network' else data
            rx=number(network.get('rx_bytes_per_second' if kind=='server_network' else 'rx'))
            tx=number(network.get('tx_bytes_per_second' if kind=='server_network' else 'tx'))
            for label,value,y in [('↓',rx,73),('↑',tx,116)]:
                text(cr,label,14,y,28,accent)
                fitted_text(cr,server.format_rate(value) if value is not None else '—',48,y,26,fg,w-60)
            if kind=='network':
                history=data.get('history',{}); samples=history.get('rx',[])
                maximum=max([v for v in samples+history.get('tx',[]) if v is not None]+[1])
                for key,shade in [('rx',accent),('tx',muted)]:
                    color(cr,shade,.9);cr.set_line_width(2);started=False
                    for i,value in enumerate(history.get(key,[])):
                        if value is None:started=False;continue
                        x=16+i*(w-32)/39;y=h-22-value/maximum*40
                        if started:cr.line_to(x,y)
                        else:cr.move_to(x,y);started=True
                    cr.stroke()
                text(cr,'ALL INTERFACES · 3 MIN',14,h-5,8,muted)
            else:
                fitted_text(cr,data.get('label','Server'),14,h-22,12,muted,w-28)
            return
        from server_popup import container_list, container_state, docker_summary, draw_rack
        docker = data.get('docker') or {}
        rows = container_list(docker) if docker.get('available') else []

        def service_label(value, x, y, size, shade, width):
            # Keep long service names legible without shrinking the entire row.
            cr.select_font_face('Google Sans')
            cr.set_font_size(size)
            if cr.text_extents(value).x_advance > width:
                value = value[:32]
                while value and cr.text_extents(value+'…').x_advance > width:
                    value = value[:-1]
                value += '…'
            text(cr, value, x, y, size, shade)

        def service(row, x, y, width, compact):
            state = container_state(row)
            active = state in ('healthy', 'running')
            error = state in ('unhealthy', 'restarting', 'dead')
            shade = accent if active or error else muted
            rounded(cr, x, y, width, 26, 12)
            color(cr, shade, .24 if error else .10)
            cr.fill()
            if error:
                text(cr, '!', x+11, y+17, 15, fg, center=True)
            else:
                cr.arc(x+11, y+13, 3, 0, math.tau)
                color(cr, shade)
                cr.set_line_width(1.5)
                if active:
                    cr.fill()
                else:
                    cr.stroke()
            name = str(row.get('name') or row.get('id') or 'Container')
            service_label(name, x+21, y+17, 12, fg, width-29 if compact else 114)
            if not compact:
                fitted_text(cr, state, x+143, y+17, 11, shade, 63)
                detail = row.get('status') or row.get('service') or row.get('image') or ''
                service_label(detail, x+212, y+17, 10, muted, width-220)

        if kind == 'server_containers':
            if not docker.get('available'):
                text(cr, '—', 14, 85, 46, fg)
                text(cr, 'Docker unavailable', 14, 122, 13, muted)
                return
            # Rotate through complete pages on the existing ten-second feed cadence.
            pages = max(1, (len(rows)+4)//5)
            page = int(time.monotonic()//10) % pages
            if pages > 1:
                text(cr, f'{page+1} / {pages}', w-40, 23, 11, accent, center=True)
            fitted_text(cr, docker_summary(docker), 14, 49, 14, accent, w-28)
            for i, row in enumerate(rows[page*5:page*5+5]):
                service(row, 14, 61+i*31, w-28, False)
            if not rows:
                text(cr, 'No container details', 14, 112, 13, muted)
            return

        uptime = number((data.get('host') or {}).get('uptime_seconds'))
        text(cr, 'UP '+(server.format_duration(uptime) if uptime is not None else '—'), w-53, 23, 11, muted, center=True)
        service_label(data.get('label') or 'Server', 14, 48, 20, fg, w-110)
        if len(rows) > 4:
            text(cr, f'+{len(rows)-4} more', w-53, 47, 11, accent, center=True)
        root = server._root_filesystem(data) or {}
        values = [number((data.get('cpu') or {}).get('percent')),
                  number((data.get('memory') or {}).get('percent')), number(root.get('percent'))]
        draw_rack(cr, 6, 48, 92, values, self.app.colors)
        for i, (label, value) in enumerate(zip(('CPU', 'RAM', 'Disk'), values)):
            y = 69 + i*29
            text(cr, label, 107, y, 12, muted)
            text(cr, server.percent(value), w-35, y, 15, fg, center=True)
            step = (w-204)/15
            for j in range(15):
                rounded(cr, 145+j*step, y-9, step-2, 8, 2)
                color(cr, accent, .95 if value is not None and j < round(value*.15) else .18)
                cr.fill()
        text(cr, 'DOCKER', 14, 150, 11, accent)
        summary = docker_summary(docker) if docker.get('available') else 'Unavailable'
        fitted_text(cr, summary, 75, 150, 11, muted, w-90)
        width = (w-34)/2
        for i, row in enumerate(rows[:4]):
            service(row, 14+i%2*(width+6), 158+i//2*30, width, True)
        if not rows:
            network = data.get('network') or {}
            for i, (arrow, key) in enumerate((('↓', 'rx_bytes_per_second'), ('↑', 'tx_bytes_per_second'))):
                rate = server.format_rate(network[key]) if network.get(key) is not None else '—'
                fitted_text(cr, f'{arrow}  {rate}', 14+i*(width+6), 189, 15, fg, width)

    def draw_live(self,cr,w,h,item):
        # Exact normalized cubic contours exported from AndroidX MaterialShapes.
        shape=PIXEL_SHAPES[item['kind']]
        phase=time.monotonic()*.12 if item.get('animated',item['kind'] in LIVE_KINDS) else 0
        cr.save();cr.translate(w/2,h/2);cr.rotate(phase)
        size=min(w,h)*(.74+.04*math.cos(phase*3))
        cr.scale(size,size);cr.translate(-.5,-.5)
        curves=shape['cubics']
        cr.move_to(*curves[0][:2])
        for curve in curves:cr.curve_to(*curve[2:])
        cr.close_path();color(cr,self.app.colors[3]);cr.fill();cr.restore()

    def draw_material(self,cr,kind,phase,accent,fg):
        """Slowly rotating Pixel Material You shapes."""
        if kind=='puffy':
            cr.rotate(phase*.13);color(cr,accent)
            flower(cr,0,0,68,12,phase*.05)
            color(cr,fg,.85);cr.arc(0,0,15+2*math.sin(phase),0,math.tau);cr.fill()
        elif kind=='sunny':
            cr.rotate(phase*.11);spikes=12
            color(cr,accent);cr.new_sub_path()
            for i in range(spikes*2):
                angle=i*math.tau/(spikes*2);radius=70 if i%2==0 else 53
                x,y=radius*math.cos(angle),radius*math.sin(angle)
                if i:cr.line_to(x,y)
                else:cr.move_to(x,y)
            cr.close_path();cr.fill()
            color(cr,fg,.85);cr.arc(0,0,25+2*math.cos(phase),0,math.tau);cr.fill()
        else:
            sides={'cookie4':4,'cookie6':6,'cookie7':7,'cookie9':9,'cookie12':12}[kind]
            roundness={4:.34,6:.27,7:.25,9:.22,12:.18}[sides]
            cr.rotate(phase*.16);color(cr,accent)
            rounded_polygon(cr,sides,70,roundness);cr.fill()
            color(cr,fg,.8);cr.arc(0,0,14+1.5*math.sin(phase),0,math.tau);cr.fill()

    def draw_audio(self,cr,w,h):
        text(cr,'Equalizer',18,28,13,self.app.colors[5])
        step=(w-36)/24
        for i,value in enumerate(self.app.audio.values):
            height=max(4,(h-67)*value/100)
            color(cr,self.app.colors[3],.4+.6*value/100)
            rounded(cr,18+i*step,h-20-height,max(2,step-4),height,5);cr.fill()
        if self.app.audio.error:text(cr,self.app.audio.error[:48],18,h/2,11,self.app.colors[5])

    def draw_metric(self,cr,w,h,kind):
        data=self.app.metric_data.get(kind,{'value':'…','detail':'Waiting for sample','fraction':None})
        accent,fg,muted=self.app.colors[3:6]
        value=self.app.metric_fraction(kind)
        cx,cy,r=69,h/2-3,53
        cr.set_line_width(6);cr.set_line_cap(cairo.LINE_CAP_ROUND)
        start=-math.pi/2+.07;span=math.tau-.14
        color(cr,accent,.2);cr.arc(cx,cy,r,start,start+span);cr.stroke()
        if value is not None and value>0:
            color(cr,accent)
            count=max(2,int(180*value))
            for i in range(count+1):
                angle=start+span*value*i/count
                radius=r+2.6*math.sin((angle-start)*12)
                x,y=cx+radius*math.cos(angle),cy+radius*math.sin(angle)
                if i:cr.line_to(x,y)
                else:cr.move_to(x,y)
            cr.stroke()
        center='—' if value is None else f'{value*100:.0f}%'
        fitted_text(cr,center,cx,cy+9,27,fg,85,center=True)
        x=141;available=w-x-8
        fitted_text(cr,layouts.SPECS[kind][0].upper(),x,42,13,accent,available)
        fitted_text(cr,data['value'],x,78,27,fg,available)
        # Wrap real details instead of clipping GPU names or memory amounts.
        words=data['detail'].split();lines=['']
        cr.select_font_face('Google Sans');cr.set_font_size(10)
        for word in words:
            candidate=(lines[-1]+' '+word).strip()
            if lines[-1] and cr.text_extents(candidate).width>available:lines.append(word)
            else:lines[-1]=candidate
        for i,line in enumerate(lines[:3]):
            fitted_text(cr,line,x,101+i*15,10,muted,available)



class Widgets(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='local.homelet.DesktopWidgets',flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.views={};self.editor=None;self.chooser=None;self.layout={};self.monitors={};self.monitor_scales={};self.prepare_timer=None;self.monitor_watches={};self.monitor_refresh=None
        self.weather_data={};self.weather_offline=False;self.fetching=False;self.weather_due=0;self.weather_retry=0
        self.feeds=Feeds(GLib.idle_add,self.redraw)
        self.colors=palettes.PALETTES[palettes.selected()]
        self.audio=Spectrum(self.redraw_audio);self.minute=None
        self.metrics=Metrics();self.metric_data={};self.metric_busy=False;self.metric_updated=0;self.metric_previous={};self.metric_transition=0;self.animation_timer=None
        self.connect('startup',self.start);self.connect('command-line',self.command);self.connect('shutdown',self.shutdown)

    def start(self,*_):
        self.hold();font_setup();self.layout=layouts.load();self.display=Gdk.Display.get_default()
        self.css=Gtk.CssProvider();self.refresh_style()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),self.css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.refresh_monitors()
        self.display.connect('monitor-added',self.queue_monitor_refresh)
        self.display.connect('monitor-removed',self.queue_monitor_refresh)
        layouts.STATE.parent.mkdir(parents=True,exist_ok=True)
        self.watcher=Gio.File.new_for_path(str(layouts.STATE.parent)).monitor_directory(Gio.FileMonitorFlags.NONE,None)
        self.watcher.connect('changed',self.changed)
        self.timer=GLib.timeout_add_seconds(5,self.tick)
        self.clock_timer=GLib.timeout_add(max(1,int((60-time.time()%60)*1000)),self.clock_tick)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGTERM,lambda:self.quit() or False)

    def refresh_style(self):
        folder=HERE.parents[1]/'waybar'
        self.css.load_from_data((folder/'popups.css').read_bytes()+b'\n'+(folder/'colors.css').read_bytes()+b'\n.editor-toolbar { background: @surface; border-radius: 18px; padding: 12px; }')

    def command(self,app,invocation):
        raw=invocation.get_arguments()[1:]
        if '--quit' in raw:self.quit();return 0
        monitor=None;args=[];idx=0
        while idx<len(raw):
            if raw[idx]=='--monitor' and idx+1<len(raw):
                monitor=raw[idx+1];idx+=2
            else:
                args.append(raw[idx]);idx+=1
        if args and args[0] in ('edit','lock-edit'):
            lock=args[0]=='lock-edit';allowed=layouts.ALL_SPECS if lock else layouts.SPECS
            kind=args[1] if len(args)>1 and args[1] in allowed else None
            if self.editor:
                if kind and self.editor.lock==lock:self.editor.add(kind)
                self.editor.window.present()
            elif monitor and monitor in self.monitors:
                self.pending_kind=kind;self.begin_edit(monitor,lock)
            else:self.pending_kind=kind;self.choose_monitor(lock)
        return 0

    def queue_monitor_refresh(self,*_):
        if self.monitor_refresh:GLib.source_remove(self.monitor_refresh)
        def refresh():
            self.monitor_refresh=None;return self.refresh_monitors()
        self.monitor_refresh=GLib.timeout_add(300,refresh)

    def refresh_monitors(self):
        try:rows=json.loads(subprocess.check_output(['hyprctl','monitors','-j'],text=True,timeout=3))
        except (OSError,ValueError,subprocess.SubprocessError):rows=[]
        monitors={}
        for i in range(self.display.get_n_monitors()):
            monitor=self.display.get_monitor(i);g=monitor.get_geometry()
            if monitor not in self.monitor_watches:
                self.monitor_watches[monitor]=[monitor.connect('notify::'+prop,self.queue_monitor_refresh) for prop in ('geometry','scale-factor')]
            connector=Gdk.Screen.get_default().get_monitor_plug_name(i)
            row=next((r for r in rows if r.get('name')==connector),None)
            if row is None and not connector:
                row=next((r for r in rows if r.get('x')==g.x and r.get('y')==g.y),None)
            name=connector or (row['name'] if row else f'{monitor.get_model() or "Display"}-{i}')
            monitors[name]=monitor;self.monitor_scales[name]=row.get('scale',1) if row else 1
        for monitor in list(self.monitor_watches):
            if monitor not in monitors.values():
                for handler in self.monitor_watches.pop(monitor):monitor.disconnect(handler)
        self.monitors=monitors
        if self.editor and self.editor.name not in monitors:self.end_edit(False)
        self.rebuild();self.schedule_lock();return False

    def rebuild(self):
        for view in self.views.values():view.window.destroy()
        self.views={}
        for name,monitor in self.monitors.items():
            if self.layout.get(name) and not (self.editor and self.editor.name==name):self.views[name]=Surface(self,name,monitor)
        self.sync_data()

    def changed(self,watcher,file,other,event):
        if file.get_basename()=='widgets.json' and not self.editor:
            self.layout=layouts.load();self.rebuild()
        elif file.get_basename()=='lock-widgets.json' and not self.editor:
            self.schedule_lock()
        elif file.get_basename()=='palette.json':
            self.colors=palettes.PALETTES[palettes.selected()];self.refresh_style();self.redraw();self.schedule_lock()

    def choose_monitor(self,lock=False):
        if self.editor:self.editor.window.present();return
        if self.chooser:self.chooser.present();return
        win=Gtk.ApplicationWindow(application=self,title='Widget displays');self.chooser=win
        typing_sound.attach_window(win)
        win.set_decorated(False);win.set_app_paintable(True)
        visual=win.get_screen().get_rgba_visual()
        if visual:win.set_visual(visual)
        win.connect('draw',draw_surface)
        Layer.init_for_window(win);Layer.set_namespace(win,'minimal-popup')
        popup_position.bind_monitor(win,popup_position.resolve_monitor(popup_position.capture()))
        Layer.set_layer(win,Layer.Layer.OVERLAY);Layer.set_keyboard_mode(win,Layer.KeyboardMode.EXCLUSIVE)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10);box.set_border_width(22);win.add(box)
        box.pack_start(Gtk.Label(label='Choose a lock screen to edit' if lock else 'Choose a screen to edit'),False,False,0)
        for name,monitor in self.monitors.items():
            g=monitor.get_geometry();b=Gtk.Button(label=f'{name} · {g.width} × {g.height}')
            b.connect('clicked',lambda _,key=name:self.begin_edit(key,lock));box.pack_start(b,False,False,0)
        cancel=Gtk.Button(label='Cancel');cancel.connect('clicked',lambda *_:win.destroy());box.pack_start(cancel,False,False,0)
        win.connect('destroy',lambda *_:setattr(self,'chooser',None))
        win.connect('key-press-event',lambda w,e:w.destroy() if e.keyval==Gdk.KEY_Escape else False)
        win.show_all()

    def begin_edit(self,name,lock=False):
        if self.chooser:self.chooser.destroy()
        if name not in self.monitors:return
        if name in self.views:self.views.pop(name).window.destroy()
        self.editor=Surface(self,name,self.monitors[name],True,lock)
        kind=getattr(self,'pending_kind',None);self.pending_kind=None
        if kind:self.editor.add(kind)
        self.sync_data()

    def end_edit(self,save):
        if not self.editor:return
        if save:
            try:
                items=[layouts.fit(item,self.editor.size()) for item in self.editor.items]
                if self.editor.lock:lock_layout.save(self.editor.name,items,self.editor.size())
                else:layouts.save_monitor(self.editor.name,items)
            except OSError as exc:
                dialog=Gtk.MessageDialog(transient_for=self.editor.window,modal=True,message_type=Gtk.MessageType.ERROR,buttons=Gtk.ButtonsType.OK,text='Could not save widgets',secondary_text=str(exc));dialog.run();dialog.destroy();return
        self.editor.window.destroy();self.editor=None;self.layout=layouts.load();self.rebuild();self.schedule_lock()

    def schedule_lock(self):
        if self.prepare_timer:GLib.source_remove(self.prepare_timer)
        def prepare():
            self.prepare_timer=None
            try:
                screens={name:(m.get_geometry().width,m.get_geometry().height,self.monitor_scales.get(name,1)) for name,m in self.monitors.items()}
                lock_layout.prepare(screens,self)
            except (OSError,ValueError) as error:print(f'Lock preview preparation failed: {error}',file=sys.stderr)
            return False
        self.prepare_timer=GLib.timeout_add(200,prepare)

    def all_items(self):
        return [item for view in [*self.views.values(),*([self.editor] if self.editor else [])] for item in view.items]

    def sync_data(self):
        kinds={i['kind'] for i in self.all_items()}
        self.audio.sync('visualizer' in kinds)
        self.feeds.sync(kinds)
        self.ensure_animation()
        wanted=kinds & METRIC_KINDS
        if wanted and not self.metric_busy and time.monotonic()-self.metric_updated>=2:
            self.metric_busy=True
            def sample():
                data=self.metrics.sample(wanted)
                GLib.idle_add(self.got_metrics,data)
            threading.Thread(target=sample,daemon=True).start()
        if 'weather' in kinds and not self.fetching and time.monotonic()>=self.weather_due:
            self.fetching=True
            def fetch():
                try:result=weather.weather(details=True);error=False
                except weather.ERRORS:result=None;error=True
                GLib.idle_add(self.got_weather,result,error)
            threading.Thread(target=fetch,daemon=True).start()

    def got_metrics(self,data):
        self.metric_previous={kind:self.metric_fraction(kind) for kind in data}
        self.metric_busy=False;self.metric_updated=time.monotonic();self.metric_transition=self.metric_updated;self.metric_data.update(data)
        self.ensure_animation();self.redraw();return False

    def metric_fraction(self,kind):
        value=self.metric_data.get(kind,{}).get('fraction')
        if value is None:return None
        old=self.metric_previous.get(kind)
        if old is None:return max(0,min(1,value))
        progress=max(0,min(1,(time.monotonic()-self.metric_transition)/.8))
        return max(0,min(1,old+(value-old)*(1-(1-progress)**4)))

    def ensure_animation(self):
        active=any(i['kind'] in LIVE_KINDS|STATIC_KINDS and i.get('animated', i['kind'] in LIVE_KINDS) for i in self.all_items()) or time.monotonic()-self.metric_transition<.8
        if active and self.animation_timer is None:self.animation_timer=GLib.timeout_add(33,self.animate)
        elif not active and self.animation_timer is not None:
            GLib.source_remove(self.animation_timer);self.animation_timer=None

    def animate(self):
        transition=time.monotonic()-self.metric_transition<.85;active=False
        for view in [*self.views.values(),*([self.editor] if self.editor else [])]:
            for item in view.items:
                if (item['kind'] in LIVE_KINDS|STATIC_KINDS and item.get('animated', item['kind'] in LIVE_KINDS)) or (transition and item['kind'] in METRIC_KINDS):
                    active=True;x,y,w,h=view.rect(item)
                    view.area.queue_draw_area(math.floor(x),math.floor(y),math.ceil(w)+2,math.ceil(h)+2)
        if not active:self.animation_timer=None
        return active

    def got_weather(self,result,error):
        self.fetching=False;self.weather_offline=error
        self.weather_retry=weather.retry_delay(self.weather_retry) if error else 0
        self.weather_due=time.monotonic()+(self.weather_retry or 600)
        if result:self.weather_data=result
        self.redraw();return False

    def redraw(self):
        for view in [*self.views.values(),*([self.editor] if self.editor else [])]:view.area.queue_draw()

    def redraw_audio(self):
        for view in [*self.views.values(),*([self.editor] if self.editor else [])]:
            if any(i['kind']=='visualizer' for i in view.items):view.area.queue_draw()

    def clock_tick(self):
        self.redraw()
        self.clock_timer=GLib.timeout_add(max(1,int((60-time.time()%60)*1000)),self.clock_tick)
        return False

    def tick(self):
        self.sync_data();return True

    def shutdown(self,*_):
        self.feeds.stop()
        self.audio.stop()
        if self.prepare_timer:GLib.source_remove(self.prepare_timer)
        if self.monitor_refresh:GLib.source_remove(self.monitor_refresh)
        if self.animation_timer is not None:GLib.source_remove(self.animation_timer)
        if hasattr(self,'timer'):GLib.source_remove(self.timer)
        if hasattr(self,'clock_timer'):GLib.source_remove(self.clock_timer)
        for view in self.views.values():view.window.destroy()
        if self.editor:self.editor.window.destroy()

if __name__=='__main__':
    raise SystemExit(Widgets().run(sys.argv))
