"""Capture the panel click once and place menus in monitor-local logical pixels."""
import json
import subprocess


def left_margin(pointer_x, width, screen_width, gap=8):
    return round(max(gap, min(pointer_x - width / 2, max(gap, screen_width - width - gap))))


def capture():
    try:
        def query(kind):
            return json.loads(subprocess.check_output(['hyprctl', '-j', kind], text=True, timeout=1))
        cursor = query('cursorpos')
        for monitor in query('monitors'):
            width, height = monitor['width'], monitor['height']
            if monitor.get('transform', 0) % 2:
                width, height = height, width
            width /= monitor['scale']; height /= monitor['scale']
            x, y = cursor['x'] - monitor['x'], cursor['y'] - monitor['y']
            if 0 <= x < width and 0 <= y < height:
                return {'name': monitor['name'], 'x': x, 'width': width,
                        'global_x': cursor['x'], 'global_y': cursor['y']}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        pass
    return None


def attach(window, origin):
    from gi.repository import Gdk, GtkLayerShell as Layer
    Layer.set_anchor(window, Layer.Edge.TOP, True)
    # The compositor already offsets us by Waybar's exclusive zone.
    Layer.set_margin(window, Layer.Edge.TOP, 8)
    if origin is None:
        return
    display = Gdk.Display.get_default()
    screen = Gdk.Screen.get_default()
    monitor = next((display.get_monitor(i) for i in range(display.get_n_monitors())
                    if screen.get_monitor_plug_name(i) == origin['name']), None)
    if monitor is None:
        monitor = display.get_monitor_at_point(int(origin['global_x']), int(origin['global_y']))
    Layer.set_monitor(window, monitor)
    Layer.set_anchor(window, Layer.Edge.LEFT, True)
    def position(widget, allocation):
        margin = left_margin(origin['x'], allocation.width, origin['width'])
        if Layer.get_margin(window, Layer.Edge.LEFT) != margin:
            Layer.set_margin(window, Layer.Edge.LEFT, margin)
    window.connect('size-allocate', position)


def fuzzel_args(origin):
    if origin is None:
        return ['--anchor=top', '--y-margin=8']
    # Fixed character width of the connection menus, including horizontal padding.
    width = min(460, max(120, origin['width'] - 16))
    return ['--anchor=top-left', '--y-margin=8', '--output=' + origin['name'],
            '--width=' + str(max(8, int((width - 40) / 10))),
            '--x-margin=' + str(left_margin(origin['x'], width, origin['width']))]


def attach_drawer(window,origin):
    """Use the clicked monitor but anchor the system panel to its right edge."""
    from gi.repository import Gdk, GtkLayerShell as Layer
    display=Gdk.Display.get_default()
    monitor=display.get_monitor_at_point(int(origin['global_x']),int(origin['global_y'])) if origin else display.get_primary_monitor() or display.get_monitor(0)
    if monitor:Layer.set_monitor(window,monitor)
    width=monitor.get_geometry().width if monitor else 1920
    window.set_size_request(min(420,max(240,width-16)),-1)
    Layer.set_exclusive_zone(window,0)
    for edge in (Layer.Edge.TOP,Layer.Edge.BOTTOM,Layer.Edge.RIGHT):
        Layer.set_anchor(window,edge,True);Layer.set_margin(window,edge,8)
    Layer.set_anchor(window,Layer.Edge.LEFT,False)
