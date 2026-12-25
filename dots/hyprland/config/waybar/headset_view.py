"""On-demand GTK 3 OpenGL turntable. No external model viewer or animation loop."""
import ctypes as c
import math
from pathlib import Path

from gi.repository import Gdk, Gtk

VERTEX = b'''#version 330 core
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(p * 2. - 1., 0., 1.);
}'''


def program(gl, vertex, fragment):
    """Compile a shader pair; GTK owns the context and framebuffer."""
    handle = gl.glCreateProgram()
    try:
        for kind, source in ((0x8B31, vertex), (0x8B30, fragment)):
            shader = gl.glCreateShader(kind)
            gl.glShaderSource(shader, 1, c.byref(c.c_char_p(source)), None)
            gl.glCompileShader(shader)
            gl.glAttachShader(handle, shader)
            gl.glDeleteShader(shader)
            check(gl.glGetShaderiv, gl.glGetShaderInfoLog, shader, 0x8B81)  # COMPILE_STATUS
        gl.glLinkProgram(handle)
        check(gl.glGetProgramiv, gl.glGetProgramInfoLog, handle, 0x8B82)  # LINK_STATUS
        return handle
    except Exception:
        gl.glDeleteProgram(handle)
        raise


def check(query, info, handle, status):
    ok = c.c_int()
    query(handle, status, c.byref(ok))
    if not ok.value:
        log = c.create_string_buffer(2048)
        info(handle, len(log), None, log)
        raise RuntimeError(log.value.decode(errors='replace'))


class DeviceView(Gtk.GLArea):
    def __init__(self, fallback, model, name, pose):
        super().__init__()
        self.model, self.pose = model, pose
        self.feature = 0
        self.fallback = fallback
        self.handle = None
        self.drag = None
        self.set_required_version(3, 3)
        self.set_has_alpha(True)
        self.set_auto_render(False)
        self.set_can_focus(True)
        self.set_view_name(name)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK |
                        Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.connect('realize', self.setup)
        self.connect('unrealize', self.release)
        self.connect('render', self.render_model)
        self.connect('style-updated', lambda *_: self.queue_render())
        self.connect('button-press-event', self.press)
        self.connect('button-release-event', self.drop)
        self.connect('motion-notify-event', self.motion)
        self.connect('scroll-event', self.scroll)
        self.connect('key-press-event', self.key)
        self.reset()

    def set_view_name(self, name):
        self.get_accessible().set_name(name + ' 3D view. Arrow keys rotate, plus and minus zoom, Home resets.')

    def create_program(self, gl):
        studio = Path(__file__).with_name('studio.frag').read_bytes()
        fragment = studio.replace(b'// DEVICE', Path(__file__).with_name(self.model + '.frag').read_bytes())
        return program(gl, VERTEX, fragment)

    def setup(self, *_):
        self.make_current()
        if self.get_error():
            self.fallback()
            return
        try:
            self.gl = gl = c.CDLL('libGL.so.1')
            self.vao = c.c_uint()
            self.handle = self.create_program(gl)
            self.feature_location = gl.glGetUniformLocation(self.handle, b'feature')
            gl.glGenVertexArrays(1, c.byref(self.vao))
            self.view_location = gl.glGetUniformLocation(self.handle, b'view')
            self.zoom_location = gl.glGetUniformLocation(self.handle, b'zoom')
            self.accent_location = gl.glGetUniformLocation(self.handle, b'accent')
        except (OSError, AttributeError, RuntimeError) as error:
            print(self.model, '3D unavailable:', error)
            self.fallback()

    def release(self, *_):
        if self.handle:
            self.make_current()
            self.gl.glDeleteVertexArrays(1, c.byref(self.vao))
            self.gl.glDeleteProgram(self.handle)
            self.handle = None

    def render_model(self, *_):
        if not self.handle:
            return False
        gl = self.gl
        scale = self.get_scale_factor()
        w, h = self.get_allocated_width() * scale, self.get_allocated_height() * scale
        style = self.get_style_context()
        found, accent = style.lookup_color('primary')
        if not found:
            accent = style.get_color(style.get_state())
        gl.glUseProgram(self.handle)
        gl.glUniform1f(self.feature_location, c.c_float(self.feature))
        gl.glUniform3f(self.accent_location, *map(c.c_float, (accent.red, accent.green, accent.blue)))
        gl.glUniform4f(self.view_location, *map(c.c_float, (w, h, self.yaw, self.pitch)))
        gl.glUniform1f(self.zoom_location, c.c_float(self.zoom))
        gl.glBindVertexArray(self.vao)
        self.draw_geometry(gl)
        gl.glBindVertexArray(0)
        gl.glUseProgram(0)
        return True

    def draw_geometry(self, gl):
        gl.glDrawArrays(4, 0, 3)  # GL_TRIANGLES

    def reset(self, *_):
        self.set_view(*self.pose)

    def highlight(self, feature):
        if self.feature != feature:
            self.feature = feature
            self.queue_render()

    def set_view(self, yaw, pitch, zoom):
        self.yaw = yaw % math.tau
        self.pitch = min(1.45, max(-1.45, pitch))
        self.zoom = min(1.65, max(.7, zoom))
        self.queue_render()

    def press(self, _, event):
        if event.button != 1:
            return False
        self.grab_focus()
        if event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self.reset()
        self.drag = event.x, event.y, self.yaw, self.pitch
        return True

    def motion(self, _, event):
        if self.drag:
            x, y, yaw, pitch = self.drag
            speed = math.tau / max(200, self.get_allocated_width())
            self.set_view(yaw + (x - event.x) * speed, pitch + (event.y - y) * speed * .65, self.zoom)
        return True

    def drop(self, _, event):
        self.drag = None
        return True

    def scroll(self, _, event):
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            delta = event.delta_y
        elif event.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.UP):
            delta = 1 if event.direction == Gdk.ScrollDirection.DOWN else -1
        else:
            return False
        self.set_view(self.yaw, self.pitch, self.zoom - delta * .09)
        return True

    def key(self, _, event):
        steps = {Gdk.KEY_Left: (.2, 0, 0), Gdk.KEY_Right: (-.2, 0, 0),
                 Gdk.KEY_Up: (0, -.16, 0), Gdk.KEY_Down: (0, .16, 0),
                 Gdk.KEY_plus: (0, 0, .1), Gdk.KEY_minus: (0, 0, -.1)}
        if event.keyval == Gdk.KEY_Home:
            self.reset()
        elif event.keyval in steps:
            x, y, z = steps[event.keyval]
            self.set_view(self.yaw + x, self.pitch + y, self.zoom + z)
        else:
            return False
        return True


class HeadsetView(DeviceView):
    def __init__(self, fallback):
        super().__init__(fallback, 'g435', 'G435', (.84, .16, .80))


class DeviceStage(Gtk.Overlay):
    """Palette-lit turntable with an icon fallback on non-GL displays."""
    def __init__(self, model, name, pose, icon, size, view_class=DeviceView):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        backdrop = Gtk.DrawingArea()
        backdrop.set_size_request(size, size)
        backdrop.connect('draw', self.draw_light)
        self.add(backdrop)
        self.stack = Gtk.Stack()
        self.add_overlay(self.stack)
        fallback = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG)
        fallback.set_pixel_size(size // 3)
        self.view = view_class(lambda: self.stack.set_visible_child(fallback), model, name, pose)
        self.view.set_tooltip_text('Drag to rotate · Scroll to zoom · Double-click to reset')
        self.stack.add_named(self.view, 'model')
        self.stack.add_named(fallback, 'icon')

    @staticmethod
    def draw_light(widget, cr):
        import cairo
        style = widget.get_style_context()
        ok, color = style.lookup_color('primary')
        if not ok:
            color = style.get_color(style.get_state())
        rgb = color.red, color.green, color.blue
        x, y = widget.get_allocated_width() / 2, widget.get_allocated_height() / 2
        r = min(x, y) * .96
        glow = cairo.RadialGradient(x, y - .36*r, 0, x, y, r)
        glow.add_color_stop_rgba(0, *rgb, .33)
        glow.add_color_stop_rgba(1, *rgb, .065)
        cr.arc(x, y, r, 0, math.tau)
        cr.set_source(glow)
        cr.fill_preserve()
        cr.set_source_rgba(*rgb, .18)
        cr.stroke()
