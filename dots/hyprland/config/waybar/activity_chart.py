"""Activity plots. A single Cairo surface shares geometry with pointer hit testing."""
import datetime as dt
import math

import cairo
from gi.repository import Gdk, Gtk

from app_activity import DAY, buckets, duration
from dashboard_ui import color


LEVELS = (.10, .32, .53, .76, 1.)


def square(cr, x, y, side):
    radius = side * .24
    cr.new_sub_path()
    for i, (cx, cy) in enumerate(((side-radius, radius), (side-radius, side-radius),
                                   (radius, side-radius), (radius, radius))):
        cr.arc(x+cx, y+cy, radius, (i-1)*math.pi/2, i*math.pi/2)
    cr.close_path()


def hour_column(cr, x, bottom, step, seconds, accent):
    # Six stacked units of duration, not a reconstruction of individual minutes.
    for row in range(6):
        fraction = min(1., max(0., seconds/600 - row))
        color(cr, accent, LEVELS[math.ceil(4*fraction)])
        square(cr, x + .08*step, bottom - (row+.92)*step, .84*step)
        cr.fill()


def bucket_label(start, period, i):
    if period == 'day':
        return f'{i:02}:00'
    if period == 'year':
        return start.replace(month=i+1).strftime('%B')
    return (start + i*DAY).strftime('%d %b')


class Chart(Gtk.DrawingArea):
    def __init__(self, colors, select, *, counts=False):
        super().__init__()
        self.accent, self.fg, self.muted = colors[3:]
        self.bg = colors[1]
        self.select = select
        self.counts = counts
        self.format_value = (lambda n: f"{int(n):,}") if counts else duration
        self.cells = self.hover = None
        self.targets = []
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
                        Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw', self.paint)
        self.connect('button-press-event', self.click)
        self.connect('motion-notify-event', lambda _, e: self.highlight(self.hit(e.x, e.y)))
        self.connect('leave-notify-event', lambda *_: self.highlight(None))
        self.set_has_tooltip(True)
        self.connect('query-tooltip', self.tooltip)

    def update(self, start, period, cells, mode):
        self.start, self.period, self.cells, self.mode = start, period, cells, mode
        self.bars = buckets(start, period, cells)
        self.targets.clear()
        self.hover = None
        self.queue_draw()

    def highlight(self, target):
        if self.hover != target:
            self.hover = target
            self.queue_draw()

    def hit(self, x, y):
        return next((t for t in self.targets if t[0] <= x < t[2] and t[1] <= y < t[3]), None)

    def tooltip(self, _, x, y, keyboard, tip):
        target = self.hit(x, y)
        if not target:
            return False
        tip.set_text(target[4])
        return True

    def click(self, _, event):
        target = self.hit(event.x, event.y)
        if target and event.button == 1 and self.period != 'day':
            self.select('month' if self.period == 'year' and self.mode != 'grid' else 'day', target[5])
        return False

    def text(self, cr, x, y, text, ink=None):
        color(cr, ink or self.muted)
        ext = cr.text_extents(text)
        cr.move_to(x - ext.width/2 - ext.x_bearing, y + ext.height/2)
        cr.show_text(text)
        cr.new_path()

    def paint(self, area, cr):
        if not self.cells:
            return False
        self.targets.clear()
        self.now = dt.datetime.now()
        w, h = area.get_allocated_width(), area.get_allocated_height()
        cr.select_font_face('Google Sans')
        cr.set_font_size(11)
        if self.mode == 'grid':
            self.grid(cr, w, h)
        else:
            self.graph(cr, w, h)
        if self.hover and self.hover in self.targets:
            x, y, right, bottom = self.hover[:4]
            color(cr, self.fg)
            cr.set_line_width(1.5)
            cr.rectangle(x+.5, y+.5, right-x-1, bottom-y-1)
            cr.stroke()
        return False

    def grid(self, cr, w, h):
        period = self.period
        offset = self.start.weekday() if period in ('month', 'year') else 0
        weeks = math.ceil((len(self.cells)+offset)/7)
        cols, rows = {'day': (24, 6), 'week': (24, 7), 'month': (7, weeks), 'year': (weeks, 7)}[period]
        left = 32 if period != 'month' else 0
        step = min((w-left)/cols, (h-32)/rows)
        if step <= 0:
            return
        x0, y0 = (w+left-cols*step)/2, (h+20-rows*step)/2
        for i in range(cols):
            x = x0 + (i+.5)*step
            if period == 'month':
                self.text(cr, x, y0-12, (self.start+(i-offset)*DAY).strftime('%a'))
            elif period != 'year' and i % (3 if step >= 12 else 6) == 0:
                self.text(cr, x, y0-12, f'{i:02}')
        if period in ('year', 'week'):
            for i in range(7):
                if step >= 13 or i in (0, 3, 6):
                    self.text(cr, x0-17, y0+(i+.5)*step, (self.start+(i-offset)*DAY).strftime('%a'))
        peak = max(self.cells) or 1
        if period == 'day':
            for value in (0, 30, 60):
                self.text(cr, x0-18, y0+(6-value/10)*step, self.format_value(peak*value/60) if self.counts else f'{value}m')
        for i, amount in enumerate(self.cells):
            if period in ('day', 'week'):
                row, col = divmod(i, 24)
                day = self.start + row*DAY
                stamp = f'{day:%a, %d %b}  ·  {col:02}:00'
            else:
                row, col = divmod(i+offset, 7)
                day = self.start + i*DAY
                stamp = f'{day:%a, %d %b %Y}'
                if period == 'year':
                    row, col = col, row
                    if day.day == 1 and (step >= 8 or day.month % 2):
                        self.text(cr, x0+(col+1)*step, y0-12, day.strftime('%b'))
            x, y = x0 + col*step, y0 + row*step
            future = day > self.now.date() or (day == self.now.date() and period in ('week', 'day')
                                               and col > self.now.hour)
            bottom = y + (6 if period == 'day' else 1)*step
            if not future:
                self.targets.append((x, y, x+step, bottom, stamp+'  ·  '+self.format_value(amount), day))
            if period == 'day':
                hour_column(cr, x, bottom, step, amount*3600/peak if self.counts else amount, self.accent)
                continue
            level = math.ceil(4*amount/peak)
            color(cr, self.accent, .035 if future else LEVELS[level])
            square(cr, x+.08*step, y+.08*step, .84*step)
            cr.fill()
            if period == 'month' and step >= 18:
                self.text(cr, x+step/2, y+step/2, str(day.day), self.bg if level >= 2 else self.fg)
            if day == self.now.date() and (period != 'week' or col == self.now.hour):
                square(cr, x+.04*step, y+.04*step, .92*step)
                color(cr, self.fg)
                cr.set_line_width(1.4)
                cr.stroke()

    def graph(self, cr, w, h):
        left, top, base = 62, 12, h-28
        step = (w-left)/len(self.bars)
        if step <= 0 or base <= top:
            return
        peak = max(max(self.bars), 2 if self.counts else 60)
        for part in (0, .5, 1):
            y = base - part*(base-top)
            self.text(cr, 29, y, self.format_value(peak*part))
            color(cr, self.muted, .18)
            cr.set_line_width(1)
            cr.move_to(left, y); cr.line_to(w, y); cr.stroke()
        points = []
        for i, amount in enumerate(self.bars):
            day = self.start if self.period == 'day' else (self.start.replace(month=i+1)
                    if self.period == 'year' else self.start + i*DAY)
            x, y = left+(i+.5)*step, base-amount/peak*(base-top)
            tick = {'week': day.strftime('%a'), 'month': str(i+1), 'year': day.strftime('%b'),
                    'day': f'{i:02}'}[self.period]
            if not i % max(1, math.ceil(27/step)):
                self.text(cr, x, base+17, tick)
            if day > self.now.date() or (self.period == 'day' and day == self.now.date() and i > self.now.hour):
                continue
            stamp = bucket_label(self.start, self.period, i)
            self.targets.append((x-step/2, top, x+step/2, base+6, stamp+'  ·  '+self.format_value(amount), day))
            points.append((x, y))
            if self.mode == 'bars' and amount:
                height = max(3, base-y)
                width = min(32, step*.63, height)
                color(cr, self.accent, 1 if amount == peak else .65)
                cr.set_line_width(width)
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                cr.move_to(x, base-width/2)
                cr.line_to(x, base-height+width/2)
                cr.stroke()
        if self.mode == 'line' and points:
            cr.move_to(*points[0])
            for x, y in points[1:]:
                cr.line_to(x, y)
            color(cr, self.accent)
            cr.set_line_width(2.5)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.stroke_preserve()
            cr.line_to(points[-1][0], base); cr.line_to(points[0][0], base)
            fill = cairo.LinearGradient(0, top, 0, base)
            rgb = cr.get_source().get_rgba()[:3]
            fill.add_color_stop_rgba(0, *rgb, .36)
            fill.add_color_stop_rgba(1, *rgb, .02)
            cr.set_source(fill); cr.fill()
            for x, y in points:
                color(cr, self.accent)
                cr.arc(x, y, 3, 0, math.tau); cr.fill()
