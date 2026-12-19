"""Native-resolution screenshot edits. History retains gestures, not full-screen bitmaps."""
from dataclasses import dataclass
import math
import sys

import cairo
from PIL import Image, ImageFilter


@dataclass
class Gesture:
    tool: str
    points: list
    color: tuple
    width: int
    text: str = ''

    def bounds(self):
        (x, y), (a, b) = self.points[0], self.points[-1]
        left, top = math.floor(min(x, a)), math.floor(min(y, b))
        return left, top, math.ceil(max(x, a))-left, math.ceil(max(y, b))-top

    def paint(self, cr):
        x, y = self.points[0]
        a, b = self.points[-1]
        left, top, w, h = self.bounds()
        cr.set_source_rgb(*self.color)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_width(self.width)
        if self.tool in ('Pen', 'Marker'):
            if self.tool == 'Marker':
                cr.set_source_rgba(*self.color, .38)
                cr.set_line_width(self.width*4)
            cr.move_to(x, y)
            for point in self.points:
                cr.line_to(*point)
        elif self.tool == 'Arrow':
            angle = math.atan2(b-y, a-x)
            length = min(math.hypot(b-y, a-x)*.55, self.width*3+12)
            cr.move_to(x, y); cr.line_to(a, b)
            for phi in (angle-.52, angle+.52):
                cr.move_to(a, b)
                cr.line_to(a-length*math.cos(phi), b-length*math.sin(phi))
        elif self.tool == 'Box':
            cr.rectangle(left, top, w, h)
        elif self.tool == 'Oval' and w and h:
            cr.save()
            cr.translate(left+w/2, top+h/2); cr.scale(w/2, h/2)
            cr.arc(0, 0, 1, 0, math.tau)
            cr.restore()
        elif self.tool == 'Text':
            cr.select_font_face('Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            size = 14 + self.width*3
            cr.set_font_size(size)
            cr.move_to(x, y + size)
            cr.show_text(self.text)
        elif self.tool == 'Cover':
            cr.rectangle(left, top, w, h); cr.fill()
        elif self.tool in ('Blur', 'Pixel', 'Crop'):
            # Lightweight selection while dragging; run the filter only on release.
            cr.rectangle(left, top, w, h)
            cr.set_source_rgba(0, 0, 0, .35); cr.fill_preserve()
            cr.set_source_rgb(1, 1, 1); cr.set_dash([6, 4]); cr.set_line_width(2)
        cr.stroke()


def region(source, left, top, width, height):
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    cr = cairo.Context(out)
    cr.set_source_surface(source, -left, -top)
    cr.paint()
    return out


def filtered(part, tool, strength):
    # RGB24 is stored in native-endian 32-bit words. Operate only on the selection.
    raw = 'BGRX' if sys.byteorder == 'little' else 'XRGB'
    size = part.get_width(), part.get_height()
    part.flush()
    image = Image.frombytes('RGB', size, bytes(part.get_data()), 'raw', raw)
    if tool == 'Blur':
        image = image.filter(ImageFilter.GaussianBlur(radius=3+strength*2))
    else:
        small = tuple(max(1, n//(4+strength*2)) for n in size)
        image = image.resize(small, Image.Resampling.BOX).resize(size, Image.Resampling.NEAREST)
    part.get_data()[:] = image.tobytes('raw', raw)
    part.mark_dirty()


def framed(image, accent):
    width, height = image.get_width(), image.get_height()
    pad = max(12, round(min(width, height)*.09))
    radius = min(width/2, height/2, pad*.55)
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, width+2*pad, height+2*pad)
    cr = cairo.Context(out)
    gradient = cairo.LinearGradient(0, 0, width+2*pad, height+2*pad)
    for position, intensity in ((0, 1), (.6, .52), (1, .23)):
        gradient.add_color_stop_rgb(position, *(v*intensity for v in accent))
    cr.set_source(gradient); cr.paint()
    cr.translate(pad, pad)
    for i, (x, y) in enumerate(((width-radius, radius), (width-radius, height-radius),
                                (radius, height-radius), (radius, radius))):
        cr.arc(x, y, radius, (i-1)*math.pi/2, i*math.pi/2)
    cr.close_path()
    cr.set_source_rgba(0, 0, 0, .04)
    for step in range(1, 13):
        cr.set_line_width(step*pad/14)
        cr.stroke_preserve()
    cr.clip(); cr.set_source_surface(image); cr.paint()
    return out


class Canvas:
    def __init__(self, source):
        self.source = source
        self.done = []
        self.undone = []
        self.reset()

    @property
    def size(self):
        return self.image.get_width(), self.image.get_height()

    def reset(self):
        self.image = region(self.source, 0, 0, self.source.get_width(), self.source.get_height())

    def apply(self, gesture):
        cr = cairo.Context(self.image)
        if gesture.tool == 'Frame':
            self.image = framed(self.image, gesture.color)
        elif gesture.tool in ('Blur', 'Pixel', 'Crop'):
            x, y, w, h = gesture.bounds()
            if w < 1 or h < 1:
                return False
            part = region(self.image, x, y, w, h)
            if gesture.tool == 'Crop':
                self.image = part
            else:
                filtered(part, gesture.tool, gesture.width)
                cr.set_source_surface(part, x, y)
                cr.paint()
        else:
            gesture.paint(cr)
        return True

    def commit(self, gesture):
        if self.apply(gesture):
            self.done.append(gesture)
            self.undone.clear()

    def undo(self):
        if self.done:
            self.undone.append(self.done.pop())
            self.reset()
            for gesture in self.done:
                self.apply(gesture)

    def redo(self):
        if self.undone:
            gesture = self.undone.pop()
            self.apply(gesture)
            self.done.append(gesture)
