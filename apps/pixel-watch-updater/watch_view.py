"""Interactive GTK 3 OpenGL 3.3 studio turntable for the 3D Google Pixel Watch 4 model.

Caching strategy:
  - L0 GPU texture LRU (up to 16 high-detail 4x SSAA frames) -> 0.1ms blit on redraws & pose switches.
  - L1 OpenGL shader program binary disk cache -> skips GLSL recompile on subsequent launches.
  - L2 Disk RGBA frame cache (~/.cache/homelet/pixel-watch-updater/frames/) -> instant cold-start frame.
  - Adaptive quality: fast 60fps pass (u_quality=0) during drag/transitions, automatic 4x SSAA + soft-shadow
    upgrade (u_quality=1) 140ms after motion settles, cached immediately for zero idle GPU usage.
"""
from collections import OrderedDict
import ctypes as c
import math
from pathlib import Path
import threading
import time

import cairo
from gi.repository import Gdk, GLib, Gtk
import render_cache as rcache

VERTEX = b'''#version 330 core
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(p * 2. - 1., 0., 1.);
}'''

BLIT_FRAG = b'''#version 330 core
uniform sampler2D tex;
out vec4 color;
void main() {
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(tex, 0));
    color = texture(tex, uv);
}'''

# Named camera poses: (yaw, pitch, zoom)
POSES = {
    'front': (0.69, 0.27, 1.57),             # Display, crown and inside of the band
    'crown': (math.pi / 2, 0.0, 1.55),       # Closed loop and clasp in profile
    'back':  (math.pi - 0.84, -0.20, 1.51),  # See the sensors through the loop
    'pins':  (-1.35, 0.12, 1.51),            # Charging pads and speaker
}

FINISHES = (
    ('Obsidian', 0.0),
    ('Porcelain', 1.0),
    ('Moonstone', 2.0),
    ('Iris', 3.0),
    ('Theme', 4.0),
)

MAX_GPU_TEXTURES = 16
REFINE_DELAY_MS = 140


def _check(query, info, handle, status):
    ok = c.c_int()
    query(handle, status, c.byref(ok))
    if not ok.value:
        log = c.create_string_buffer(4096)
        info(handle, len(log), None, log)
        raise RuntimeError(log.value.decode(errors='replace'))


def _gl_identity(gl):
    gl.glGetString.restype = c.c_char_p
    parts = []
    for enum in (0x1F00, 0x1F01, 0x1F02):  # VENDOR, RENDERER, VERSION
        val = gl.glGetString(enum)
        parts.append(val.decode('utf-8', errors='replace') if val else '')
    return '|'.join(parts)


def _compile_program(gl, vertex, fragment, binary_digest=None, gl_ident=''):
    handle = gl.glCreateProgram()
    try:
        if binary_digest and hasattr(gl, 'glProgramBinary'):
            cached = rcache.load_program_binary(binary_digest, gl_ident)
            if cached is not None:
                fmt, blob = cached
                buf = c.create_string_buffer(blob, len(blob))
                gl.glProgramBinary(handle, c.c_uint(fmt), buf, c.c_int(len(blob)))
                ok = c.c_int()
                gl.glGetProgramiv(handle, 0x8B82, c.byref(ok))  # GL_LINK_STATUS
                if ok.value:
                    return handle

        if binary_digest and hasattr(gl, 'glProgramParameteri'):
            gl.glProgramParameteri(handle, 0x8257, 1)  # GL_PROGRAM_BINARY_RETRIEVABLE_HINT

        for kind, source in ((0x8B31, vertex), (0x8B30, fragment)):
            shader = gl.glCreateShader(kind)
            gl.glShaderSource(shader, 1, c.byref(c.c_char_p(source)), None)
            gl.glCompileShader(shader)
            gl.glAttachShader(handle, shader)
            gl.glDeleteShader(shader)
            _check(gl.glGetShaderiv, gl.glGetShaderInfoLog, shader, 0x8B81)
        gl.glLinkProgram(handle)
        _check(gl.glGetProgramiv, gl.glGetProgramInfoLog, handle, 0x8B82)

        if binary_digest and hasattr(gl, 'glGetProgramBinary'):
            bin_len = c.c_int(0)
            gl.glGetProgramiv(handle, 0x8741, c.byref(bin_len))  # GL_PROGRAM_BINARY_LENGTH
            if bin_len.value > 0:
                out_len = c.c_int(0)
                out_fmt = c.c_uint(0)
                out_buf = c.create_string_buffer(bin_len.value)
                gl.glGetProgramBinary(handle, bin_len.value, c.byref(out_len), c.byref(out_fmt), out_buf)
                if out_len.value > 0:
                    rcache.save_program_binary(binary_digest, gl_ident, out_fmt.value, out_buf.raw[:out_len.value])

        return handle
    except Exception:
        gl.glDeleteProgram(handle)
        raise


def _shortest_angle_delta(current, target):
    return (target - current + math.pi) % math.tau - math.pi


class Watch3DView(Gtk.GLArea):
    """Drag-to-rotate, scroll-to-zoom 3D Google Pixel Watch 4 shader view with multi-level caching."""

    def __init__(self, fallback):
        super().__init__()
        self.fallback = fallback
        self.handle = None
        self.blit_handle = None
        self.gl = None
        self.vao = None
        self.fbo = None
        self.shader_digest = ''
        self.drag = None
        self.default_pose = POSES['front']
        self.yaw, self.pitch, self.zoom = self.default_pose
        self.state = 0.0       # 0=standby(AOD), 1=connected, 2=pairing/confirm, 3=installing, 4=done
        self.progress = 0.0
        self.finish = 0.0      # Default Obsidian
        self.start_time = time.monotonic()
        self._anim_timer = None
        self._refine_timer = None
        self._transition = None
        self._interactive = False
        self._gpu_cache = OrderedDict()  # cache_key -> (tex_id, w, h)

        self.set_required_version(3, 3)
        self.set_has_alpha(True)
        self.set_auto_render(False)
        self.set_can_focus(True)
        self.set_tooltip_text('Drag to rotate · Scroll to zoom · Double-click to reset')
        self.get_accessible().set_name('Google Pixel Watch 4 3D view')
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.BUTTON1_MOTION_MASK
            | Gdk.EventMask.SCROLL_MASK
            | Gdk.EventMask.SMOOTH_SCROLL_MASK
        )
        self.connect('realize', self._setup)
        self.connect('unrealize', self._release)
        self.connect('render', self._render)
        self.connect('style-updated', lambda *_: self.queue_render())
        self.connect('button-press-event', self._press)
        self.connect('button-release-event', self._release_drag)
        self.connect('motion-notify-event', self._motion)
        self.connect('scroll-event', self._scroll)
        self.connect('key-press-event', self._key)

    def _setup(self, *_):
        self.make_current()
        if self.get_error():
            self.fallback()
            return
        try:
            self.gl = gl = c.CDLL('libGL.so.1')
            self.vao = c.c_uint()
            self.fbo = c.c_uint()
            frag = Path(__file__).with_name('pixelwatch4.frag').read_bytes()
            self.shader_digest = rcache.shader_digest(VERTEX, frag)
            gl_ident = _gl_identity(gl)
            self.handle = _compile_program(gl, VERTEX, frag, self.shader_digest, gl_ident)
            self.blit_handle = _compile_program(gl, VERTEX, BLIT_FRAG)
            gl.glGenVertexArrays(1, c.byref(self.vao))
            gl.glGenFramebuffers(1, c.byref(self.fbo))
            self._loc_view = gl.glGetUniformLocation(self.handle, b'view')
            self._loc_zoom = gl.glGetUniformLocation(self.handle, b'zoom')
            self._loc_accent = gl.glGetUniformLocation(self.handle, b'accent')
            self._loc_time = gl.glGetUniformLocation(self.handle, b'u_time')
            self._loc_state = gl.glGetUniformLocation(self.handle, b'u_state')
            self._loc_progress = gl.glGetUniformLocation(self.handle, b'u_progress')
            self._loc_finish = gl.glGetUniformLocation(self.handle, b'u_finish')
            self._loc_quality = gl.glGetUniformLocation(self.handle, b'u_quality')
            self._loc_tex = gl.glGetUniformLocation(self.blit_handle, b'tex')
        except (OSError, AttributeError, RuntimeError) as error:
            print('Pixel Watch 4 3D unavailable:', error)
            self.fallback()

    def _clear_gpu_cache(self):
        if self.gl and self._gpu_cache:
            for tex_id, _, _ in self._gpu_cache.values():
                t = c.c_uint(tex_id)
                self.gl.glDeleteTextures(1, c.byref(t))
        self._gpu_cache.clear()

    def _release(self, *_):
        self._stop_timer()
        self._cancel_refine()
        if self.handle and self.gl:
            self.make_current()
            self._clear_gpu_cache()
            self.gl.glDeleteFramebuffers(1, c.byref(self.fbo))
            self.gl.glDeleteVertexArrays(1, c.byref(self.vao))
            self.gl.glDeleteProgram(self.handle)
            if self.blit_handle:
                self.gl.glDeleteProgram(self.blit_handle)
            self.handle = None
            self.blit_handle = None

    def _accent_rgb(self):
        style = self.get_style_context()
        found, accent = style.lookup_color('primary')
        if not found:
            accent = style.get_color(style.get_state())
        return (accent.red, accent.green, accent.blue)

    def _is_cacheable(self):
        return (
            not self._interactive
            and self.drag is None
            and self._transition is None
            and self.state not in (2.0, 3.0)
        )

    def _create_texture(self, gl, w, h, rgba_bytes=None):
        tex = c.c_uint()
        gl.glGenTextures(1, c.byref(tex))
        gl.glBindTexture(0x0DE1, tex.value)
        gl.glTexParameteri(0x0DE1, 0x2801, 0x2600)
        gl.glTexParameteri(0x0DE1, 0x2800, 0x2600)
        gl.glTexParameteri(0x0DE1, 0x2802, 0x812F)
        gl.glTexParameteri(0x0DE1, 0x2803, 0x812F)
        data_ptr = c.create_string_buffer(rgba_bytes, len(rgba_bytes)) if rgba_bytes is not None else None
        gl.glTexImage2D(0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, data_ptr)
        gl.glBindTexture(0x0DE1, 0)
        return tex.value

    def _store_gpu_texture(self, key, tex_id, w, h):
        self._gpu_cache[key] = (tex_id, w, h)
        self._gpu_cache.move_to_end(key)
        while len(self._gpu_cache) > MAX_GPU_TEXTURES:
            _, (old_tex, _, _) = self._gpu_cache.popitem(last=False)
            t = c.c_uint(old_tex)
            self.gl.glDeleteTextures(1, c.byref(t))

    def _draw_raymarch(self, gl, w, h, accent_rgb, elapsed, quality):
        gl.glClearColor(c.c_float(0.0), c.c_float(0.0), c.c_float(0.0), c.c_float(0.0))
        gl.glClear(0x4000)
        gl.glUseProgram(self.handle)
        gl.glUniform4f(self._loc_view, c.c_float(w), c.c_float(h), c.c_float(self.yaw), c.c_float(self.pitch))
        gl.glUniform1f(self._loc_zoom, c.c_float(self.zoom))
        gl.glUniform3f(self._loc_accent, *(c.c_float(v) for v in accent_rgb))
        gl.glUniform1f(self._loc_time, c.c_float(elapsed))
        gl.glUniform1f(self._loc_state, c.c_float(self.state))
        gl.glUniform1f(self._loc_progress, c.c_float(self.progress))
        gl.glUniform1f(self._loc_finish, c.c_float(self.finish))
        gl.glUniform1f(self._loc_quality, c.c_float(quality))
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(4, 0, 3)
        gl.glBindVertexArray(0)
        gl.glUseProgram(0)

    def _blit_texture(self, gl, tex_id):
        gl.glClearColor(c.c_float(0.0), c.c_float(0.0), c.c_float(0.0), c.c_float(0.0))
        gl.glClear(0x4000)
        gl.glUseProgram(self.blit_handle)
        gl.glActiveTexture(0x84C0)
        gl.glBindTexture(0x0DE1, tex_id)
        gl.glUniform1i(self._loc_tex, 0)
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(4, 0, 3)
        gl.glBindVertexArray(0)
        gl.glBindTexture(0x0DE1, 0)
        gl.glUseProgram(0)

    def _render_to_cache_texture(self, gl, key, w, h, accent_rgb):
        prev_fbo = c.c_int(0)
        prev_vp = (c.c_int * 4)()
        gl.glGetIntegerv(0x8CA6, c.byref(prev_fbo))
        gl.glGetIntegerv(0x0BA2, prev_vp)

        tex_id = self._create_texture(gl, w, h, None)
        gl.glBindFramebuffer(0x8D40, self.fbo.value)
        gl.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, tex_id, 0)
        status = gl.glCheckFramebufferStatus(0x8D40)
        if status != 0x8CD5:
            gl.glBindFramebuffer(0x8D40, prev_fbo.value)
            gl.glViewport(prev_vp[0], prev_vp[1], prev_vp[2], prev_vp[3])
            t = c.c_uint(tex_id)
            gl.glDeleteTextures(1, c.byref(t))
            return None

        gl.glViewport(0, 0, w, h)
        self._draw_raymarch(gl, w, h, accent_rgb, 1.2, 1.0)

        raw = (c.c_ubyte * (w * h * 4))()
        gl.glReadPixels(0, 0, w, h, 0x1908, 0x1401, raw)
        rgba_bytes = bytes(raw)
        threading.Thread(
            target=rcache.save_frame,
            args=(key, w, h, rgba_bytes),
            daemon=True,
        ).start()

        gl.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, 0, 0)
        gl.glBindFramebuffer(0x8D40, prev_fbo.value)
        gl.glViewport(prev_vp[0], prev_vp[1], prev_vp[2], prev_vp[3])

        self._store_gpu_texture(key, tex_id, w, h)
        return tex_id

    def _render(self, *_):
        if not self.handle or not self.gl:
            return False
        gl = self.gl
        scale = self.get_scale_factor()
        w = max(1, int(self.get_allocated_width() * scale))
        h = max(1, int(self.get_allocated_height() * scale))
        accent_rgb = self._accent_rgb()

        if self._is_cacheable():
            key = rcache.frame_cache_key(
                self.shader_digest, w, h, self.yaw, self.pitch, self.zoom,
                self.state, self.finish, accent_rgb,
            )
            cached = self._gpu_cache.get(key)
            if cached is not None and cached[1] == w and cached[2] == h:
                self._gpu_cache.move_to_end(key)
                self._blit_texture(gl, cached[0])
                return True

            disk_rgba = rcache.load_frame(key, w, h)
            if disk_rgba is not None:
                tex_id = self._create_texture(gl, w, h, disk_rgba)
                self._store_gpu_texture(key, tex_id, w, h)
                self._blit_texture(gl, tex_id)
                return True

            tex_id = self._render_to_cache_texture(gl, key, w, h, accent_rgb)
            if tex_id is not None:
                self._blit_texture(gl, tex_id)
                return True
            self._draw_raymarch(gl, w, h, accent_rgb, 1.2, 1.0)
            return True

        elapsed = (time.monotonic() - self.start_time) % 3600.0
        self._draw_raymarch(gl, w, h, accent_rgb, elapsed, 0.0)
        return True

    def _schedule_refine(self):
        self._interactive = True
        self._cancel_refine()
        self._refine_timer = GLib.timeout_add(REFINE_DELAY_MS, self._commit_refine)

    def _cancel_refine(self):
        if self._refine_timer is not None:
            GLib.source_remove(self._refine_timer)
            self._refine_timer = None

    def _commit_refine(self):
        self._refine_timer = None
        self._interactive = False
        self.queue_render()
        return False

    def _needs_animation(self):
        return self._transition is not None or self.state in (2.0, 3.0)

    def _ensure_timer(self):
        if self._needs_animation() and self._anim_timer is None:
            self._anim_timer = GLib.timeout_add(33, self._tick)
        elif not self._needs_animation():
            self._stop_timer()

    def _stop_timer(self):
        if self._anim_timer is not None:
            GLib.source_remove(self._anim_timer)
            self._anim_timer = None

    def _tick(self):
        if self._transition is not None:
            t0, dur, y0, p0, z0, y1, p1, z1 = self._transition
            u = min(1.0, (time.monotonic() - t0) / dur)
            ease = 1.0 - (1.0 - u) ** 3
            self.yaw = (y0 + _shortest_angle_delta(y0, y1) * ease) % math.tau
            self.pitch = p0 + (p1 - p0) * ease
            self.zoom = z0 + (z1 - z0) * ease
            if u >= 1.0:
                self.yaw, self.pitch, self.zoom = y1 % math.tau, p1, z1
                self._transition = None
                self._interactive = False
        self.queue_render()
        if not self._needs_animation():
            self._anim_timer = None
            return False
        return True

    def set_pose(self, key, animate=True):
        target = POSES.get(key, self.default_pose)
        self._cancel_refine()
        if not animate:
            self._transition = None
            self._interactive = False
            self.set_view(*target, interactive=False)
            return
        self._interactive = True
        self._transition = (
            time.monotonic(), 0.38,
            self.yaw, self.pitch, self.zoom,
            target[0], target[1], target[2],
        )
        self._ensure_timer()

    def set_finish(self, finish_id):
        if self.finish != float(finish_id):
            self.finish = float(finish_id)
            self._interactive = False
            self.queue_render()

    def set_device_state(self, state_id, progress=None):
        self.state = float(state_id)
        if progress is not None:
            self.progress = max(0.0, min(1.0, float(progress)))
        if self.state not in (2.0, 3.0) and self.drag is None and self._transition is None:
            self._interactive = False
        self._ensure_timer()
        self.queue_render()

    def set_view(self, yaw, pitch, zoom, interactive=True):
        self.yaw = yaw % math.tau
        self.pitch = min(1.45, max(-1.45, pitch))
        self.zoom = min(2.15, max(0.70, zoom))
        if interactive:
            self._schedule_refine()
        self.queue_render()

    def reset(self):
        self.set_pose('front', animate=True)

    def _press(self, _, event):
        if event.button != 1:
            return False
        self.grab_focus()
        self._transition = None
        if event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self.reset()
            return True
        self._cancel_refine()
        self._interactive = True
        self.drag = (event.x, event.y, self.yaw, self.pitch)
        return True

    def _motion(self, _, event):
        if self.drag:
            x, y, yaw, pitch = self.drag
            speed = math.tau / max(220, self.get_allocated_width())
            self.set_view(yaw + (x - event.x) * speed, pitch + (event.y - y) * speed * 0.65, self.zoom, interactive=True)
        return True

    def _release_drag(self, _, event):
        if self.drag is not None:
            self.drag = None
            self._schedule_refine()
        return True

    def _scroll(self, _, event):
        self._transition = None
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            delta = event.delta_y
        elif event.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.UP):
            delta = 1.0 if event.direction == Gdk.ScrollDirection.DOWN else -1.0
        else:
            return False
        self.set_view(self.yaw, self.pitch, self.zoom - delta * 0.09, interactive=True)
        return True

    def _key(self, _, event):
        steps = {
            Gdk.KEY_Left: (0.20, 0.0, 0.0),
            Gdk.KEY_Right: (-0.20, 0.0, 0.0),
            Gdk.KEY_Up: (0.0, -0.16, 0.0),
            Gdk.KEY_Down: (0.0, 0.16, 0.0),
            Gdk.KEY_plus: (0.0, 0.0, 0.10),
            Gdk.KEY_equal: (0.0, 0.0, 0.10),
            Gdk.KEY_minus: (0.0, 0.0, -0.10),
        }
        if event.keyval == Gdk.KEY_Home:
            self.reset()
            return True
        if event.keyval in steps:
            self._transition = None
            dx, dy, dz = steps[event.keyval]
            self.set_view(self.yaw + dx, self.pitch + dy, self.zoom + dz, interactive=True)
            return True
        return False


class WatchStage(Gtk.Overlay):
    """Studio radial-glow backdrop hosting the 3D Pixel Watch 4 turntable with 2D fallback."""

    def __init__(self, width=352, height=404):
        super().__init__()
        self.set_size_request(width, height)
        backdrop = Gtk.DrawingArea()
        backdrop.set_hexpand(True)
        backdrop.set_vexpand(True)
        backdrop.connect('draw', self._draw_studio)
        self.add(backdrop)

        self.stack = Gtk.Stack()
        self.stack.set_hexpand(True)
        self.stack.set_vexpand(True)
        self.add_overlay(self.stack)

        fallback = Gtk.DrawingArea()
        fallback.connect('draw', self._draw_fallback)
        self.view = Watch3DView(lambda: GLib.idle_add(self._show_fallback))
        self.stack.add_named(self.view, 'model')
        self.stack.add_named(fallback, 'fallback')
        self.stack.set_visible_child_name('model')

    def _show_fallback(self):
        self.stack.set_visible_child_name('fallback')
        return False

    @staticmethod
    def _accent_rgb(widget):
        style = widget.get_style_context()
        ok, col = style.lookup_color('primary')
        if not ok:
            col = style.get_color(style.get_state())
        return col.red, col.green, col.blue

    def _draw_studio(self, widget, cr):
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        rgb = self._accent_rgb(widget)
        cx, cy = w * 0.5, h * 0.5
        r = min(w, h) * 0.48

        glow = cairo.RadialGradient(cx, cy - r * 0.22, 0, cx, cy, r * 1.05)
        glow.add_color_stop_rgba(0.0, *rgb, 0.24)
        glow.add_color_stop_rgba(0.65, *rgb, 0.08)
        glow.add_color_stop_rgba(1.0, *rgb, 0.0)
        cr.arc(cx, cy, r * 1.05, 0, math.tau)
        cr.set_source(glow)
        cr.fill()

        cr.set_line_width(1.2)
        cr.set_source_rgba(*rgb, 0.14)
        cr.arc(cx, cy, r * 0.88, 0, math.tau)
        cr.stroke()
        return False

    def _draw_fallback(self, widget, cr):
        # Static render of the same buckled watch for machines without GL 3.3.
        if not hasattr(self, '_preview'):
            self._preview = cairo.ImageSurface.create_from_png(str(Path(__file__).with_name('pixelwatch4.png')))
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        size = min(w, h)
        cr.save()
        cr.translate((w - size) / 2, (h - size) / 2)
        cr.scale(size / self._preview.get_width(), size / self._preview.get_height())
        cr.set_source_surface(self._preview)
        cr.paint()
        cr.restore()
        return False
