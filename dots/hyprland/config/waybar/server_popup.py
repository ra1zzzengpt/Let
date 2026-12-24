"""Waybar server dashboard and shared rack illustration for desktop widgets."""
import math
from pathlib import Path
import subprocess
import threading

import cairo
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Pango
import palettes
import server_status


def _hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _ink(cr, hex_c, alpha=1.0):
    cr.set_source_rgba(*_hex_rgb(hex_c), alpha)


def _rrect(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -math.pi / 2), (x + w - r, y + h - r, 0),
                      (x + r, y + h - r, math.pi / 2), (x + r, y + r, math.pi)):
        cr.arc(cx, cy, r, a, a + math.pi / 2)
    cr.close_path()


def draw_rack(cr, x, y, size, readings, colors):
    """Three floating trays, with a drive light for each resource reading."""
    _, surface, raised, accent, fg, _ = colors
    cr.save()
    cr.translate(x, y)
    cr.scale(size / 160, size / 160)
    cr.set_line_width(1.3)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    glow = cairo.RadialGradient(80, 68, 0, 80, 72, 82)
    glow.add_color_stop_rgba(0, *_hex_rgb(accent), .38)
    glow.add_color_stop_rgba(1, *_hex_rgb(accent), 0)
    cr.set_source(glow)
    cr.paint()
    for i in reversed(range(3)):
        value = readings[i]
        cr.save()
        cr.translate(16, 43 + i * 36)
        # The lid, back edge and face use matching slopes in cabinet projection.
        cr.move_to(0, 0)
        for point in ((33, -30), (129, -17), (129, 10), (96, 40), (0, 27)):
            cr.line_to(*point)
        cr.close_path()
        _ink(cr, surface)
        cr.fill_preserve()
        _ink(cr, accent, .55)
        cr.stroke()
        cr.save()
        cr.transform(cairo.Matrix(1, 13 / 96, 1.1, -1, 0, 0))
        _rrect(cr, 0, 0, 96, 30, 2)
        _ink(cr, accent, .62 if not i else .24)
        cr.fill()
        for j in range(7):
            _rrect(cr, 15 + j * 5, 9, 2.7, 12, 1.3)
            _ink(cr, surface, .6)
            cr.fill()
        cr.restore()
        cr.save()
        cr.transform(cairo.Matrix(1, -30 / 33, 0, 1, 96, 13))
        for j in range(5):
            _rrect(cr, 6 + 4.5 * j, 6, 2.2, 15, 1)
            _ink(cr, accent, .38)
            cr.fill()
        cr.restore()
        cr.transform(cairo.Matrix(1, 13 / 96, 0, 1, 0, 0))
        _rrect(cr, 0, 0, 96, 27, 4)
        _ink(cr, raised)
        cr.fill_preserve()
        _ink(cr, accent, .7)
        cr.stroke()
        for j in range(10):
            _rrect(cr, 10 + 5.6 * j, 8, 3.2, 11, 1.6)
            _ink(cr, accent, .95 if value is not None and j < round(value / 10) else .18)
            cr.fill()
        for radius, shade, alpha in ((8, accent, .22), (4.5, accent, 1), (2, fg, 1)):
            cr.arc(82, 13.5, radius, 0, math.tau)
            _ink(cr, shade, alpha if value is not None else .12)
            cr.fill()
        cr.restore()
    cr.restore()


def draw_overview(area, cr, items, colors):
    _, _, raised, accent, fg, muted = colors
    w = area.get_allocated_width()
    _rrect(cr, 0, 0, w, 162, 25)
    cr.clip()
    backdrop = cairo.LinearGradient(0, 0, w, 162)
    backdrop.add_color_stop_rgba(0, *_hex_rgb(accent), .24)
    backdrop.add_color_stop_rgba(.75, *_hex_rgb(raised), .94)
    cr.set_source(backdrop)
    cr.paint()
    draw_rack(cr, 8, 2, 158, [value for _, value, _ in items], colors)
    for i, (name, value, detail) in enumerate(items):
        y = 30 + i * 48
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(15)
        _ink(cr, fg)
        cr.move_to(177, y)
        cr.show_text(name)
        cr.set_font_size(11)
        _ink(cr, muted)
        cr.move_to(250, y)
        cr.show_text(detail)
        cr.set_font_size(20)
        _ink(cr, accent)
        percent = server_status.percent(value)
        cr.move_to(w - 23 - cr.text_extents(percent).x_advance, y)
        cr.show_text(percent)
        for j in range(32):
            step = (w - 197) / 32
            _rrect(cr, 177 + j * step, y + 11, step - 3, 10, 3)
            _ink(cr, accent, .95 if value is not None and j < round(value * .32) else .16)
            cr.fill()
    return False


def draw_core_bars(cr, w, h, cores, colors):
    """Draw a compact vertical bar spectrum for server CPU threads."""
    _, surface, raised, accent, fg, muted = colors
    if not cores:
        return
    n = len(cores)
    gap = 4
    bw = max(6, (w - gap * (n - 1)) / n)
    top, bh = 16, h - 22
    for i, val in enumerate(cores):
        bx = i * (bw + gap)
        _rrect(cr, bx, top, bw, bh, min(4, bw / 2))
        _ink(cr, surface, 0.92)
        cr.fill()
        fh = max(3, bh * min(100.0, max(0.0, float(val))) / 100.0)
        _rrect(cr, bx, top + bh - fh, bw, fh, min(4, bw / 2))
        _ink(cr, accent, 0.35 + 0.65 * min(1.0, float(val) / 100.0))
        cr.fill()
        if bw >= 20:
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(8.5)
            txt = f'{val:.0f}'
            ext = cr.text_extents(txt)
            _ink(cr, muted, 0.85)
            cr.move_to(bx + bw / 2 - ext.width / 2 - ext.x_bearing, top - 4)
            cr.show_text(txt)


def container_state(row):
    """Use health for live containers, but never mask an exited or paused state."""
    state = row.get('state') or 'unknown'
    return (row.get('health') or state) if state == 'running' else state


def container_list(docker):
    # Put failing services first in compact views. Keep agent order within each group.
    priorities = {'unhealthy': 0, 'restarting': 0, 'dead': 0, 'starting': 1,
                  'paused': 1, 'running': 3, 'healthy': 3}
    return sorted(docker.get('containers') or [], key=lambda row: priorities.get(container_state(row), 2))


def docker_summary(docker):
    rows = docker.get('containers') or []
    running = docker.get('running', sum(row.get('state') == 'running' for row in rows))
    paused = docker.get('paused', sum(row.get('state') == 'paused' for row in rows))
    total = docker.get('total', len(rows))
    stopped = docker.get('stopped', max(0, total - running - paused))
    return f'{running} running · {paused} paused · {stopped} stopped'


def _status_pill(row):
    state = container_state(row)
    label = Gtk.Label(label=state, valign=Gtk.Align.CENTER)
    style = label.get_style_context()
    style.add_class('srv-pill')
    if state not in ('running', 'healthy'):
        style.add_class('srv-alert' if state in ('unhealthy', 'restarting', 'dead') else 'srv-idle')
    return label


def _container_details(row):
    compose = '/'.join(filter(None, (row.get('project'), row.get('service'))))
    status = row.get('status') or row.get('state')
    image = '  ·  '.join(filter(None, (compose, row.get('image'))))
    ports = '  ·  '.join(row.get('ports') or [])
    return '\n'.join(filter(None, (status, image, ports)))


def _container_title(row, compact=False):
    title = Gtk.Box(spacing=6)
    name = Gtk.Label(label=row.get('name') or row.get('id') or 'Container', xalign=0)
    name.get_style_context().add_class('dash-name')
    if compact:
        name.set_ellipsize(Pango.EllipsizeMode.END)
        name.set_tooltip_text(name.get_text())
    else:
        name.set_selectable(True)
        name.set_line_wrap(True)
        name.set_line_wrap_mode(Pango.WrapMode.CHAR)
    title.pack_start(name, True, True, 0)
    title.pack_end(_status_pill(row), False, False, 0)
    return title


class DockerPanel:
    """Keep the search entry and scroll position across background samples."""
    def __init__(self, pages, scroller, section):
        self.pages = pages
        self.section = section
        self.scroll = scroller.get_vadjustment()
        self.rows = []
        self.last_sample = None
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.search = Gtk.SearchEntry(placeholder_text='Search name, image, Compose service, state or port')
        self.search.connect('changed', self.filter_rows)
        page.pack_start(self.search, False, False, 0)
        page.pack_start(scroller, True, True, 0)
        pages.add_titled(page, 'Docker', 'Docker')

    def filter_rows(self, entry=None):
        query = self.search.get_text().strip().casefold()
        matches = 0
        for key, states, box in self.rows:
            visible = query in states if query in ('healthy', 'unhealthy') else query in key
            box.set_visible(visible)
            matches += visible
        if self.rows:
            self.empty.set_visible(not matches)
            self.count.set_text(f'{matches} / {len(self.rows)}' if query else f'{matches} total')
        if entry is not None:
            self.scroll.set_value(0)

    def open(self, _, name=''):
        self.pages.set_visible_child_name('Docker')
        self.search.set_text(name)
        self.scroll.set_value(0)

    def update(self, docker, containers):
        if self.last_sample == docker:
            return
        self.last_sample = docker
        self.rows.clear()
        for child in self.section.get_children():
            child.destroy()
        self.search.set_sensitive(bool(containers))
        if not docker.get('available'):
            message = 'Docker unavailable'
            if docker.get('error'):
                message += ' · ' + docker['error']
            self.section.add(Gtk.Label(label=message, xalign=0, wrap=True))
            return
        header = Gtk.Box(spacing=8)
        version = docker.get('server_version')
        summary = (f'v{version}  ·  ' if version else '') + docker_summary(docker)
        header.pack_start(Gtk.Label(label=summary, xalign=0, wrap=True), True, True, 0)
        self.count = Gtk.Label()
        self.count.get_style_context().add_class('srv-pill')
        header.pack_end(self.count, False, False, 0)
        self.section.pack_start(header, False, False, 0)
        self.empty = Gtk.Label(label='No matching containers' if containers else 'No containers reported')
        self.section.add(self.empty)
        for row in containers:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.get_style_context().add_class('srv-container')
            box.add(_container_title(row))
            details = _container_details(row)
            description = Gtk.Label(label=details, xalign=0, wrap=True, selectable=True)
            description.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            description.get_style_context().add_class('muted')
            box.add(description)
            key = ' '.join(filter(None, (row.get('name'), row.get('state'), container_state(row), details)))
            self.rows.append((key.casefold(), (row.get('state'), container_state(row)), box))
            self.section.pack_start(box, False, False, 0)

    def preview(self, parent, docker, containers):
        line = Gtk.Box(spacing=8)
        title = Gtk.Label(label='Docker', xalign=0)
        title.get_style_context().add_class('dash-name')
        line.add(title)
        summary = docker_summary(docker) if docker.get('available') else 'Unavailable'
        counts = Gtk.Label(label=summary, xalign=0)
        counts.get_style_context().add_class('muted')
        line.pack_start(counts, True, True, 0)
        link = Gtk.Button(label=f'All {len(containers)} →' if containers else 'Details →')
        link.get_style_context().add_class('srv-link')
        link.connect('clicked', self.open)
        line.pack_end(link, False, False, 0)
        parent.add(line)
        if containers:
            grid = Gtk.Grid(column_homogeneous=True, column_spacing=6, row_spacing=6)
            for i, row in enumerate(containers[:6]):
                button = Gtk.Button()
                button.get_style_context().add_class('srv-service')
                button.add(_container_title(row, compact=True))
                button.set_tooltip_text(_container_details(row))
                button.connect('clicked', self.open, row.get('name') or '')
                grid.attach(button, i % 2, i // 2, 1, 1)
            parent.add(grid)


def add_server(box, window, status_label, header):
    """Populate the redesigned Server Telemetry dashboard inside the Waybar popup."""
    window.get_style_context().add_class('server-popup')
    box.set_border_width(16)
    box.set_size_request(564, -1)
    colors = palettes.PALETTES[palettes.selected()]

    settings = Path(__file__).with_name('ssh.json')
    try:
        config = server_status.load_config(settings)
    except (OSError, ValueError) as error:
        raise ValueError(f'Cannot read {settings.name}: {error}') from None

    header.get_style_context().add_class('srv-header')

    head_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    title_line = Gtk.Box(spacing=8)
    status_pill = Gtk.Label(label='● CONNECTING')
    status_pill.get_style_context().add_class('network-badge')
    host_lbl = Gtk.Label(label=config.get('host') or 'Server', xalign=0)
    host_lbl.get_style_context().add_class('srv-hostname')
    host_lbl.set_max_width_chars(17)
    host_lbl.set_ellipsize(Pango.EllipsizeMode.END)
    title_line.pack_start(host_lbl, False, False, 0)
    title_line.pack_start(status_pill, False, False, 0)
    head_left.pack_start(title_line, False, False, 0)

    endpoint = config.get('agent_url') or f"{config.get('host', '')}:{config.get('port', 22)}"
    endpoint_label = Gtk.Label(label=endpoint, xalign=0)
    endpoint_label.set_max_width_chars(30)
    endpoint_label.set_selectable(True)
    endpoint_label.set_can_focus(False)
    endpoint_label.set_ellipsize(Pango.EllipsizeMode.END)
    endpoint_label.get_style_context().add_class('muted')
    head_left.pack_start(endpoint_label, False, False, 0)
    header.pack_start(head_left, True, True, 0)

    refresh = Gtk.Button.new_from_icon_name('view-refresh-symbolic', Gtk.IconSize.BUTTON)
    refresh.set_tooltip_text('Refresh metrics')
    refresh.get_style_context().add_class('srv-icon-btn')

    connect = Gtk.Button(label='Open SSH ↗')
    connect.get_style_context().add_class('primary')
    try:
        ssh_args = server_status.ssh_command(config)
        connect.set_tooltip_text(f"Open SSH in WezTerm ({ssh_args[-1]}:{config.get('port', 22)})")
    except ValueError as error:
        ssh_args = None
        connect.set_sensitive(False)
        connect.set_tooltip_text(str(error))

    def open_ssh(_):
        try:
            subprocess.Popen(ssh_args, start_new_session=True)
            window.destroy()
        except OSError as error:
            status_label.set_text(str(error))

    connect.connect('clicked', open_ssh)
    header.pack_end(connect, False, False, 0)
    header.pack_end(refresh, False, False, 0)

    overview = Gtk.DrawingArea()
    overview.set_size_request(532, 162)
    overview.set_no_show_all(True)
    readings = []
    overview.connect('draw', lambda a, cr: draw_overview(a, cr, readings, colors))
    box.pack_start(overview, False, False, 0)
    pages = Gtk.Stack()
    tabs = Gtk.Box(halign=Gtk.Align.CENTER)
    tabs.get_style_context().add_class('media-tabs')
    tabs.set_no_show_all(True)
    box.pack_start(tabs, False, False, 0)
    box.pack_start(pages, True, True, 0)
    sections = {}
    for title in ('System', 'Storage', 'Network', 'Docker'):
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_min_content_height(244 if title == 'Docker' else 290)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroller.add(content)
        sections[title] = content
        if title == 'Docker':
            panel = DockerPanel(pages, scroller, content)
        else:
            pages.add_titled(scroller, title, title)
    # Build every tab explicitly, even before the stack's pages have been mapped.
    buttons = {}
    for title in sections:
        button = Gtk.Button(label=title)
        button.connect('clicked', lambda _, name=title: pages.set_visible_child_name(name))
        tabs.add(button)
        buttons[title] = button

    def sync_tabs(*_):
        current = pages.get_visible_child_name()
        for name, button in buttons.items():
            if name == current:
                button.set_state_flags(Gtk.StateFlags.CHECKED, False)
            else:
                button.unset_state_flags(Gtk.StateFlags.CHECKED)

    pages.connect('notify::visible-child-name', sync_tabs)
    content = sections['System']

    def clear():
        for name, section in sections.items():
            if name == 'Docker':
                continue
            for child in section.get_children():
                child.destroy()

    def card(title=None, badge=None):
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        frame.get_style_context().add_class('srv-card')
        if title:
            top = Gtk.Box(spacing=8)
            lbl = Gtk.Label(label=title.upper(), xalign=0)
            lbl.get_style_context().add_class('srv-section')
            top.pack_start(lbl, True, True, 0)
            if badge:
                b = Gtk.Label(label=badge)
                b.get_style_context().add_class('srv-pill')
                top.pack_end(b, False, False, 0)
            frame.pack_start(top, False, False, 0)
        content.pack_start(frame, False, False, 0)
        return frame

    def bar_row(parent, left_txt, right_txt, fraction, warn=False, crit=False):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        top = Gtk.Box(spacing=8)
        l_lbl = Gtk.Label(label=left_txt, xalign=0)
        l_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        l_lbl.get_style_context().add_class('dash-name')
        r_lbl = Gtk.Label(label=right_txt, xalign=1)
        r_lbl.get_style_context().add_class('critical' if crit else 'warn' if warn else 'muted')
        top.pack_start(l_lbl, True, True, 0)
        top.pack_end(r_lbl, False, False, 0)
        bar = Gtk.ProgressBar()
        bar.set_fraction(max(0.0, min(1.0, float(fraction or 0.0))))
        if crit:
            bar.get_style_context().add_class('critical')
        elif warn:
            bar.get_style_context().add_class('warn')
        wrap.pack_start(top, False, False, 0)
        wrap.pack_start(bar, False, False, 0)
        parent.pack_start(wrap, False, False, 0)

    def render(status):
        nonlocal content
        clear()
        content = sections['System']
        host = status.get('host') or {}
        cpu = status.get('cpu') or {}
        memory = status.get('memory') or {}
        docker = status.get('docker') or {}
        disks = (status.get('disk') or {}).get('filesystems') or []
        interfaces = (status.get('network') or {}).get('interfaces') or []

        hostname = host.get('hostname') or config.get('host') or 'Server'
        host_lbl.set_text(hostname)
        status_pill.set_text('● ONLINE')

        network = status.get('network') or {}
        stats = Gtk.Box(spacing=6, homogeneous=True)
        for label, key, source, formatter in (
                ('Up', 'uptime_seconds', host, server_status.format_duration),
                ('↓', 'rx_bytes_per_second', network, server_status.format_rate),
                ('↑', 'tx_bytes_per_second', network, server_status.format_rate)):
            value = formatter(source[key]) if source.get(key) is not None else '—'
            item = Gtk.Label(label=f'{label}  {value}')
            item.get_style_context().add_class('srv-subrow')
            stats.pack_start(item, True, True, 0)
        content.pack_start(stats, False, False, 0)
        containers = container_list(docker) if docker.get('available') else []
        panel.update(docker, containers)
        panel.preview(card(), docker, containers)

        meta_parts = [p for p in (
            host.get('os'),
            f"kernel {host['kernel']}" if host.get('kernel') else None,
            host.get('arch'),
        ) if p]
        if meta_parts:
            meta_lbl = Gtk.Label(label='  ·  '.join(meta_parts), xalign=0, wrap=True)
            meta_lbl.set_selectable(True)
            meta_lbl.get_style_context().add_class('muted')
            content.pack_start(meta_lbl, False, False, 0)

        # Keep the host overview and the selected tab in place during each refresh.
        root_disk = next((d for d in disks if d.get('mount') == '/'), disks[0] if disks else {})
        cpu_sub = (f"{cpu['cores']} cores" if cpu.get('cores') else '—') + (f" · {float(cpu['temperature_c']):.0f}°C" if cpu.get('temperature_c') is not None else '')
        ram_sub = f"{server_status.format_bytes(memory.get('used'))} / {server_status.format_bytes(memory.get('total'))}"
        disk_sub = f"{server_status.format_bytes(root_disk.get('used'))} / {server_status.format_bytes(root_disk.get('total'))}" if root_disk else '—'

        readings[:] = [('CPU', cpu.get('percent'), cpu_sub), ('Memory', memory.get('percent'), ram_sub),
                       ('Disk', root_disk.get('percent'), disk_sub)]
        overview.get_accessible().set_name(' · '.join(
            f'{key} {server_status.percent(pct)} {text}' for key, pct, text in readings))
        overview.show()
        overview.queue_draw()
        for button in buttons.values():
            button.show_all()
        tabs.show()
        sync_tabs()

        load = host.get('load') or []
        load_badge = ('Load ' + ' / '.join(f'{float(v):.2f}' for v in load[:3])) if len(load) >= 3 else None
        cpu_card = card('Processor', load_badge)
        if cpu.get('model'):
            m_lbl = Gtk.Label(label=str(cpu['model']), xalign=0, wrap=True)
            m_lbl.set_selectable(True)
            m_lbl.get_style_context().add_class('dash-name')
            cpu_card.pack_start(m_lbl, False, False, 0)
        cores = cpu.get('per_core') or []
        # Keep every thread visible, including on hosts with more than 16 cores.
        for start in range(0, len(cores), 16):
            row = cores[start:start + 16]
            core_plot = Gtk.DrawingArea()
            core_plot.set_size_request(-1, 58)
            core_plot.get_accessible().set_name(' · '.join(
                f'CPU {i}: {usage:.0f}%' for i, usage in enumerate(row, start)))
            core_plot.connect('draw', lambda a, cr, c=row: draw_core_bars(
                cr, a.get_allocated_width(), a.get_allocated_height(), c, colors))
            cpu_card.pack_start(core_plot, False, False, 0)

        content = sections['Storage']
        mem_card = card('Memory & Storage', server_status.percent(memory.get('percent')))
        ram_pct = float(memory.get('percent') or 0)
        bar_row(
            mem_card,
            'RAM',
            f"{server_status.format_bytes(memory.get('used'))} / {server_status.format_bytes(memory.get('total'))}"
            + (f"  ·  avail {server_status.format_bytes(memory.get('available'))}" if memory.get('available') is not None else ''),
            ram_pct / 100.0, warn=ram_pct >= 75, crit=ram_pct >= 90,
        )
        swap = memory.get('swap') or {}
        if swap.get('total'):
            sp = float(swap.get('percent') or 0)
            bar_row(
                mem_card, 'Swap',
                f"{server_status.format_bytes(swap.get('used'))} / {server_status.format_bytes(swap.get('total'))} ({server_status.percent(sp)})",
                sp / 100.0, warn=sp >= 75, crit=sp >= 90,
            )
        for disk in disks:
            usage = float(disk.get('percent') or 0)
            bar_row(
                mem_card,
                disk.get('mount', '?'),
                f"{server_status.percent(usage)}  ·  {server_status.format_bytes(disk.get('used'))} / {server_status.format_bytes(disk.get('total'))}",
                usage / 100.0, warn=usage >= 75, crit=usage >= 90,
            )
        if not disks:
            n = Gtk.Label(label='No host filesystems reported.', xalign=0)
            n.get_style_context().add_class('muted')
            mem_card.pack_start(n, False, False, 0)

        content = sections['Network']
        net_card = card('Network', f'{len(interfaces)} iface' + ('s' if len(interfaces) != 1 else ''))
        if interfaces:
            for item in interfaces:
                row_box = Gtk.Box(spacing=10)
                row_box.get_style_context().add_class('srv-subrow')
                name_lbl = Gtk.Label(label=str(item.get('name', '?')), xalign=0)
                name_lbl.get_style_context().add_class('dash-name')
                name_lbl.set_size_request(86, -1)
                name_lbl.set_max_width_chars(10)
                name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                rates = Gtk.Label(
                    label=f"↓ {server_status.format_rate(item.get('rx_bytes_per_second'))}   ↑ {server_status.format_rate(item.get('tx_bytes_per_second'))}",
                    xalign=0,
                )
                rates.get_style_context().add_class('dash-badge')
                totals = Gtk.Label(
                    label=f"{server_status.format_bytes(item.get('rx_bytes'))} / {server_status.format_bytes(item.get('tx_bytes'))}",
                    xalign=1,
                )
                totals.get_style_context().add_class('muted')
                row_box.pack_start(name_lbl, False, False, 0)
                row_box.pack_start(rates, True, True, 0)
                row_box.pack_end(totals, False, False, 0)
                net_card.pack_start(row_box, False, False, 0)
        else:
            n = Gtk.Label(label='No host interfaces reported.', xalign=0)
            n.get_style_context().add_class('muted')
            net_card.pack_start(n, False, False, 0)

        content = sections['System']
        foot = []
        processes = host.get('processes') or {}
        if processes.get('total'):
            foot.append(f"Processes {processes.get('running', 0)} running / {processes['total']}")
        agent = status.get('agent') or {}
        if agent.get('version'):
            foot.append('Agent ' + str(agent['version']))
        if agent.get('sample_interval'):
            foot.append('Sample ' + server_status.format_duration(agent['sample_interval']))
        if foot:
            info = Gtk.Label(label='  ·  '.join(foot), xalign=0, wrap=True, selectable=True)
            info.get_style_context().add_class('muted')
            content.pack_start(info, False, False, 0)

        pages.show_all()
        panel.filter_rows()

    def finish(status, failure, fallback):
        nonlocal content
        if not alive[0]:
            return False
        if status is not None:
            render(status)
            generated = (status.get('agent') or {}).get('generated_at')
            status_label.set_text('Updated ' + generated.replace('T', ' ').replace('Z', ' UTC') if generated else '')
        else:
            clear()
            panel.update({}, [])
            overview.hide()
            tabs.hide()
            content = sections['System']
            pages.set_visible_child_name('System')
            ssh_up = (fallback or '').startswith('Status: SSH responding')
            tcp_up = (fallback or '').startswith('Status: TCP open')
            state = 'SSH only' if ssh_up else 'TCP open' if tcp_up else 'Offline'
            status_pill.set_text('● ' + state.upper())
            err_card = card('Agent Unreachable', state)
            lbl = Gtk.Label(label='Agent request failed: ' + str(failure), xalign=0, wrap=True)
            lbl.set_selectable(True)
            lbl.get_style_context().add_class('muted')
            err_card.pack_start(lbl, False, False, 0)
            if fallback:
                fb_card = card('SSH Fallback')
                fb_lbl = Gtk.Label(label=str(fallback), xalign=0, wrap=True)
                fb_lbl.set_selectable(True)
                fb_lbl.get_style_context().add_class('muted')
                fb_card.pack_start(fb_lbl, False, False, 0)
            hint_txt = (
                f'Run server_status.py --pair <agent_url> or set agent_url in {settings.name}.'
                if 'not configured' in str(failure) else
                'Token rejected: re-run server_status.py --pair or update agent.token.'
                if 'token' in str(failure).lower() else
                'Check the agent container and firewall; re-run server_status.py --pair.'
            )
            hint = Gtk.Label(label=hint_txt, xalign=0, wrap=True)
            hint.get_style_context().add_class('muted')
            err_card.pack_start(hint, False, False, 0)
            content.show_all()
            status_label.set_text('Agent unavailable · SSH reachable' if ssh_up else 'Agent unavailable')
        refresh.set_sensitive(True)
        return False

    alive = [True]

    def start(_=None):
        if not alive[0]:
            return
        refresh.set_sensitive(False)
        if not sections['System'].get_children():
            c = card('Connecting')
            lbl = Gtk.Label(label='Loading server metrics…', xalign=0)
            lbl.get_style_context().add_class('muted')
            c.pack_start(lbl, False, False, 0)
        content.show_all()
        status_label.set_text('')

        def worker():
            try:
                data = server_status.fetch(config)
                if alive[0]:
                    GLib.idle_add(finish, data, None, None)
            except (OSError, ValueError) as error:
                fb = server_status.fallback_ssh(config)
                if alive[0]:
                    GLib.idle_add(finish, None, error, fb)
            except Exception as error:
                if alive[0]:
                    GLib.idle_add(finish, None, error, None)

        threading.Thread(target=worker, daemon=True).start()

    def tick():
        if not alive[0]:
            return False
        if refresh.get_sensitive():
            start()
        return True

    refresh.connect('clicked', start)
    timer = GLib.timeout_add_seconds(15, tick)

    def cleanup(*_):
        alive[0] = False
        GLib.source_remove(timer)

    window.connect('destroy', cleanup)
    start()
