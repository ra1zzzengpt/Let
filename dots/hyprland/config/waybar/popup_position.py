"""Capture the panel click once and place menus in monitor-local logical pixels."""
import json
import os
from pathlib import Path
import subprocess


def left_margin(pointer_x, width, screen_width, gap=8):
    return round(max(gap, min(pointer_x - width / 2, max(gap, screen_width - width - gap))))


def bar_position():
    """Read the configured Waybar edge (top, bottom, left, right)."""
    cfg = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config')) / 'waybar/config.jsonc'
    try:
        pos = str(json.loads(cfg.read_text()).get('position', 'top')).strip().lower()
    except (OSError, ValueError, AttributeError):
        return 'top'
    return pos if pos in ('top', 'bottom', 'left', 'right') else 'top'


def logical_size(monitor):
    width, height = monitor['width'], monitor['height']
    if monitor.get('transform', 0) % 2:
        width, height = height, width
    scale = monitor.get('scale', 1) or 1
    return width / scale, height / scale


def capture():
    """Prefer the pointer output; fall back to keyboard focus if it is in a gap."""
    try:
        def query(kind):
            return json.loads(subprocess.check_output(['hyprctl', '-j', kind], text=True, timeout=1))
        cursor = query('cursorpos')
        monitors = query('monitors')
        for monitor in monitors:
            width, height = logical_size(monitor)
            x, y = cursor['x'] - monitor['x'], cursor['y'] - monitor['y']
            if 0 <= x < width and 0 <= y < height:
                return {'name': monitor['name'], 'x': x, 'y': y, 'width': width, 'height': height,
                        'global_x': cursor['x'], 'global_y': cursor['y']}
        monitor = next((m for m in monitors if m.get('focused')), None)
        if monitor:
            width, height = logical_size(monitor)
            return {'name': monitor['name'], 'x': width / 2, 'y': height / 2, 'width': width, 'height': height,
                    'global_x': monitor['x'] + width / 2,
                    'global_y': monitor['y'] + height / 2}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        pass
    return None


def resolve_monitor(origin, display=None, screen=None):
    """Match connector names before coordinates (GDK may round fractional scale)."""
    if display is None:
        from gi.repository import Gdk
        display, screen = Gdk.Display.get_default(), Gdk.Screen.get_default()
    if display is None or display.get_n_monitors() == 0:
        return None
    if origin:
        for i in range(display.get_n_monitors()):
            if screen.get_monitor_plug_name(i) == origin['name']:
                return display.get_monitor(i)
        monitor = display.get_monitor_at_point(int(origin['global_x']), int(origin['global_y']))
        if monitor:
            return monitor
    return display.get_primary_monitor() or display.get_monitor(0)


def toggle_here(window, monitor):
    """A repeated invocation closes only the menu on the requested output."""
    from gi.repository import GtkLayerShell as Layer
    return window is not None and Layer.get_monitor(window) == monitor


def bind_monitor(window, monitor):
    """Close transient UI when its output disappears; the next call resolves anew."""
    from gi.repository import Gdk, GtkLayerShell as Layer
    if monitor is None:
        return
    Layer.set_monitor(window, monitor)
    display = Gdk.Display.get_default()
    handler = display.connect('monitor-removed',
                              lambda _, removed: window.destroy() if removed == monitor else None)
    window.connect('destroy', lambda *_: display.disconnect(handler))


def attach(window, origin):
    from gi.repository import GtkLayerShell as Layer
    edge_name = bar_position()
    edge_map = {
        'top': Layer.Edge.TOP,
        'bottom': Layer.Edge.BOTTOM,
        'left': Layer.Edge.LEFT,
        'right': Layer.Edge.RIGHT,
    }
    primary_edge = edge_map[edge_name]
    Layer.set_anchor(window, primary_edge, True)
    # The compositor already offsets us by Waybar's exclusive zone.
    Layer.set_margin(window, primary_edge, 8)
    bind_monitor(window, resolve_monitor(origin))
    if origin is None:
        return
    if edge_name in ('top', 'bottom'):
        Layer.set_anchor(window, Layer.Edge.LEFT, True)

        def position(widget, allocation):
            margin = left_margin(origin['x'], allocation.width, origin['width'])
            if Layer.get_margin(window, Layer.Edge.LEFT) != margin:
                Layer.set_margin(window, Layer.Edge.LEFT, margin)
    else:
        Layer.set_anchor(window, Layer.Edge.TOP, True)

        def position(widget, allocation):
            py = origin.get('y', origin.get('height', 1080) / 2)
            sh = origin.get('height', 1080)
            margin = left_margin(py, allocation.height, sh)
            if Layer.get_margin(window, Layer.Edge.TOP) != margin:
                Layer.set_margin(window, Layer.Edge.TOP, margin)
    window.connect('size-allocate', position)


def fuzzel_args(origin):
    edge_name = bar_position()
    if origin is None:
        if edge_name in ('left', 'right'):
            return [f'--anchor={edge_name}', '--x-margin=8']
        return [f'--anchor={edge_name}', '--y-margin=8']
    # Fixed character width of the connection menus, including horizontal padding.
    width = min(460, max(120, origin['width'] - 16))
    chars = str(max(8, int((width - 40) / 10)))
    if edge_name in ('left', 'right'):
        py = origin.get('y', origin.get('height', 1080) / 2)
        sh = origin.get('height', 1080)
        return [f'--anchor=top-{edge_name}', '--x-margin=8', '--output=' + origin['name'],
                '--width=' + chars,
                '--y-margin=' + str(left_margin(py, 360, sh))]
    return [f'--anchor={edge_name}-left', '--y-margin=8', '--output=' + origin['name'],
            '--width=' + chars,
            '--x-margin=' + str(left_margin(origin['x'], width, origin['width']))]


def attach_drawer(window, origin, *, left=False):
    """Use the clicked monitor, stretching along the selected vertical edge."""
    from gi.repository import GtkLayerShell as Layer
    monitor = resolve_monitor(origin)
    bind_monitor(window, monitor)
    width = monitor.get_geometry().width if monitor else 1920
    window.set_size_request(min(420, max(240, width - 16)), -1)
    Layer.set_exclusive_zone(window, 0)
    side = Layer.Edge.LEFT if left else Layer.Edge.RIGHT
    for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, side):
        Layer.set_anchor(window, edge, True)
        Layer.set_margin(window, edge, 8)
    Layer.set_anchor(window, Layer.Edge.RIGHT if left else Layer.Edge.LEFT, False)
