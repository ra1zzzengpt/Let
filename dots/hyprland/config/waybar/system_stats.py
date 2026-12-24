"""Dedicated, on-demand Linux CPU and Memory popups; no background collector or argv access."""
from collections import deque
import math
import os
from pathlib import Path
import re
import shutil

import cairo
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk, Pango
import palettes


def cpu_snapshot(text):
    result = {}
    for line in text.splitlines():
        parts = line.split()
        if parts and (parts[0] == 'cpu' or (parts[0].startswith('cpu') and parts[0][3:].isdigit())):
            values = list(map(int, parts[1:9]))  # guest time already counted in user/nice
            result[parts[0]] = (sum(values), values[3] + (values[4] if len(values) > 4 else 0))
    return result


def cpu_usage(before, after):
    result = {}
    for name, (total, idle) in after.items():
        previous = before.get(name, (total, idle))
        delta = total - previous[0]
        result[name] = max(0, min(100, 100 * (1 - (idle - previous[1]) / delta))) if delta > 0 else 0
    return result


def memory_info(text):
    rows = {line.split(':')[0]: int(line.split()[1]) * 1024 for line in text.splitlines() if ':' in line}
    total = rows['MemTotal']
    available = rows.get('MemAvailable', rows.get('MemFree', 0))
    return total, total - available, rows.get('SwapTotal', 0), rows.get('SwapTotal', 0) - rows.get('SwapFree', 0)


def memory_breakdown(text):
    rows = {line.split(':')[0]: int(line.split()[1]) * 1024 for line in text.splitlines() if ':' in line}
    total = max(1, rows.get('MemTotal', 1))
    free = rows.get('MemFree', 0)
    avail = rows.get('MemAvailable', free)
    buffers = rows.get('Buffers', 0)
    cached = rows.get('Cached', 0)
    slab = rows.get('SReclaimable', 0)
    shmem = rows.get('Shmem', 0)
    page_cache = max(0, cached + slab - shmem)
    apps = max(0, total - avail)
    swap_total = rows.get('SwapTotal', 0)
    swap_used = max(0, swap_total - rows.get('SwapFree', 0))
    return {
        'total': total,
        'apps': apps,
        'available': avail,
        'free': free,
        'buffers': buffers,
        'cache': page_cache,
        'slab': slab,
        'swap_total': swap_total,
        'swap_used': swap_used,
    }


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


def _fmt_gib(num_bytes):
    if num_bytes >= 1024 ** 3:
        return f'{num_bytes / (1024 ** 3):.1f} GiB'
    return f'{num_bytes / (1024 ** 2):.0f} MiB'


def _cpu_model_name():
    try:
        for line in Path('/proc/cpuinfo').read_text(errors='ignore').splitlines():
            if line.lower().startswith('model name'):
                raw = line.split(':', 1)[1].strip()
                raw = re.sub(r'\((R|TM|tm)\)', '', raw)
                raw = re.sub(r'^\d+th Gen\s+', '', raw)
                return re.sub(r'\s+', ' ', raw).strip()
    except OSError:
        pass
    return 'Processor'


def _cpu_freq_ghz():
    freqs = []
    try:
        for p in Path('/sys/devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_cur_freq'):
            try:
                freqs.append(int(p.read_text().strip()) / 1_000_000.0)
            except (OSError, ValueError):
                pass
    except OSError:
        pass
    if freqs:
        return sum(freqs) / len(freqs), max(freqs)
    return None, None


def _cpu_temp_c():
    try:
        for hw in Path('/sys/class/hwmon').iterdir():
            name = (hw / 'name').read_text(errors='ignore').strip().lower() if (hw / 'name').exists() else ''
            if name in ('coretemp', 'k10temp', 'zenpower', 'acpitz'):
                for inp in sorted(hw.glob('temp*_input')):
                    try:
                        val = int(inp.read_text().strip()) / 1000.0
                        if 5.0 < val < 125.0:
                            return val
                    except (OSError, ValueError):
                        pass
    except OSError:
        pass
    return None


def _top_ram_processes(limit=5):
    """Aggregate RSS by short /proc/<pid>/comm name only (never reads argv or env)."""
    page_size = os.sysconf('SC_PAGE_SIZE') if hasattr(os, 'sysconf') else 4096
    totals = {}
    try:
        for entry in os.scandir('/proc'):
            if not entry.name.isdigit():
                continue
            try:
                comm = Path(entry.path, 'comm').read_text(errors='ignore').strip()
                if not comm:
                    continue
                statm = Path(entry.path, 'statm').read_text(errors='ignore').split()
                rss = int(statm[1]) * page_size
                if rss > 0:
                    totals[comm] = totals.get(comm, 0) + rss
            except (OSError, ValueError, IndexError):
                continue
    except OSError:
        pass
    return sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:limit]


def _proc_cpu_ticks():
    """Read (comm, utime+stime) per PID from /proc/<pid>/stat without touching argv/env."""
    ticks = {}
    try:
        for entry in os.scandir('/proc'):
            if not entry.name.isdigit():
                continue
            try:
                raw = Path(entry.path, 'stat').read_text(errors='ignore')
                lpar = raw.find('(')
                rpar = raw.rfind(')')
                if lpar < 0 or rpar <= lpar:
                    continue
                comm = raw[lpar + 1:rpar]
                fields = raw[rpar + 2:].split()
                cpu_t = int(fields[11]) + int(fields[12])
                ticks[int(entry.name)] = (comm, cpu_t)
            except (OSError, ValueError, IndexError):
                continue
    except OSError:
        pass
    return ticks


def _draw_area_chart(cr, w, h, series, colors, secondary=None, title='', right_badge=''):
    _, surface, raised, accent, fg, muted = colors
    ar, ag, ab = _hex_rgb(accent)
    _rrect(cr, 0, 0, w, h, 18)
    _ink(cr, raised, 0.94)
    cr.fill_preserve()
    _ink(cr, fg, 0.06)
    cr.set_line_width(1)
    cr.stroke()

    cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(9.5)
    _ink(cr, muted, 0.85)
    cr.move_to(14, 19)
    cr.show_text(title)
    if right_badge:
        ext = cr.text_extents(right_badge)
        _ink(cr, accent, 0.95)
        cr.move_to(w - 14 - ext.x_advance, 19)
        cr.show_text(right_badge)

    pad_l, pad_r, pad_t, pad_b = 14, 14, 28, 12
    gw, gh = max(1, w - pad_l - pad_r), max(1, h - pad_t - pad_b)

    # Subtle horizontal grid lines
    _ink(cr, fg, 0.08)
    cr.set_line_width(1)
    for lvl in (0, 25, 50, 75, 100):
        gy = pad_t + gh - gh * lvl / 100.0
        cr.move_to(pad_l, gy)
        cr.line_to(w - pad_r, gy)
    cr.stroke()

    # Optional secondary dashed trace (e.g. Swap %)
    if secondary and len(secondary) >= 2:
        cr.save()
        cr.set_dash([4.0, 4.0])
        _ink(cr, muted, 0.55)
        cr.set_line_width(1.6)
        for i, val in enumerate(secondary):
            px = pad_l + gw * (i + 60 - len(secondary)) / 59.0
            py = pad_t + gh - gh * min(100, max(0, val)) / 100.0
            if i:
                cr.line_to(px, py)
            else:
                cr.move_to(px, py)
        cr.stroke()
        cr.restore()

    if len(series) >= 1:
        pts = [
            (pad_l + gw * (i + 60 - len(series)) / 59.0,
             pad_t + gh - gh * min(100, max(0, val)) / 100.0)
            for i, val in enumerate(series)
        ]
        if len(pts) >= 2:
            # Smooth translucent vertical gradient fill under primary trace
            cr.new_path()
            cr.move_to(pts[0][0], pad_t + gh)
            cr.line_to(*pts[0])
            for x, y in pts[1:]:
                cr.line_to(x, y)
            cr.line_to(pts[-1][0], pad_t + gh)
            cr.close_path()
            grad = cairo.LinearGradient(0, pad_t, 0, pad_t + gh)
            grad.add_color_stop_rgba(0, ar, ag, ab, 0.34)
            grad.add_color_stop_rgba(1, ar, ag, ab, 0.02)
            cr.set_source(grad)
            cr.fill()

            cr.new_path()
            cr.move_to(*pts[0])
            for x, y in pts[1:]:
                cr.line_to(x, y)
            _ink(cr, accent, 0.96)
            cr.set_line_width(2.2)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.stroke()

        # Glowing current-value endpoint dot
        lx, ly = pts[-1]
        _ink(cr, accent, 0.30)
        cr.arc(lx, ly, 6.5, 0, math.tau)
        cr.fill()
        _ink(cr, accent)
        cr.arc(lx, ly, 3.4, 0, math.tau)
        cr.fill()


def _build_cpu_panel(box, window):
    """Dedicated CPU Telemetry Popup: radial gauge, frequency/temp, 60s curve, per-core spectrum & top apps."""
    box.set_size_request(524, -1)
    colors = palettes.PALETTES[palettes.selected()]
    _, surface, raised, accent, fg, muted = colors

    history = deque(maxlen=60)
    before = [cpu_snapshot(Path('/proc/stat').read_text())]
    core_names = sorted((k for k in before[0] if k != 'cpu'), key=lambda s: int(s[3:]))
    proc_before = [_proc_cpu_ticks()]
    cpu_model = _cpu_model_name()
    state = {
        'total': None,
        'cores': {name: 0.0 for name in core_names},
        'freq_avg': None,
        'freq_max': None,
        'temp': _cpu_temp_c(),
        'load': (0.0, 0.0, 0.0),
        'uptime': 0,
        'top': [],
    }

    # 1. Hero Header Card (Radial Gauge + Specs & Thermals)
    hero = Gtk.DrawingArea()
    hero.set_size_request(524, 134)

    def draw_hero(area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _rrect(cr, 0, 0, w, h, 22)
        _ink(cr, raised, 0.96)
        cr.fill_preserve()
        _ink(cr, accent, 0.22)
        cr.set_line_width(1)
        cr.stroke()

        # Left radial gauge
        cx, cy, rad = 68, h / 2, 46
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        start = math.pi * 0.78
        span = math.pi * 1.44
        _ink(cr, surface, 0.9)
        cr.set_line_width(9)
        cr.arc(cx, cy, rad, start, start + span)
        cr.stroke()
        val = state['total']
        if val is not None and val > 0:
            _ink(cr, accent)
            cr.set_line_width(9)
            cr.arc(cx, cy, rad, start, start + span * min(100, val) / 100.0)
            cr.stroke()

        pct_txt = '…' if val is None else f'{val:.0f}%'
        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(26)
        ext = cr.text_extents(pct_txt)
        _ink(cr, fg)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy + 7)
        cr.show_text(pct_txt)

        cr.set_font_size(9.5)
        sub = f"{state['temp']:.0f}°C" if state['temp'] is not None else 'CPU LOAD'
        ext = cr.text_extents(sub)
        _ink(cr, accent)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy + 32)
        cr.show_text(sub)

        # Right column: CPU model, pills, load avg & uptime
        rx = 136
        cr.set_font_size(10)
        _ink(cr, accent)
        cr.move_to(rx, 28)
        cr.show_text('PROCESSOR TELEMETRY')

        cr.set_font_size(17)
        title = cpu_model
        while len(title) > 8 and cr.text_extents(title).x_advance > w - rx - 18:
            title = title[:-2] + '…'
        _ink(cr, fg)
        cr.move_to(rx, 52)
        cr.show_text(title)

        # Pills: Threads · Avg Clock · Temp
        pills = [f'{len(core_names)} threads']
        if state['freq_avg'] is not None:
            pills.append(f"{state['freq_avg']:.2f} GHz avg")
        if state['freq_max'] is not None:
            pills.append(f"peak {state['freq_max']:.2f} GHz")
        px = rx
        cr.set_font_size(10.5)
        for txt in pills:
            pw = cr.text_extents(txt).x_advance + 16
            if px + pw > w - 12:
                break
            _rrect(cr, px, 64, pw, 22, 11)
            _ink(cr, accent, 0.16)
            cr.fill()
            _ink(cr, accent)
            cr.move_to(px + 8, 79)
            cr.show_text(txt)
            px += pw + 8

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11.5)
        l1, l5, l15 = state['load']
        up = state['uptime']
        _ink(cr, muted)
        cr.move_to(rx, 112)
        cr.show_text(f'Load avg  {l1:.2f} · {l5:.2f} · {l15:.2f}     Up  {up // 3600}h {up // 60 % 60:02d}m')
        return False

    hero.connect('draw', draw_hero)
    box.pack_start(hero, False, False, 0)

    # 2. Live 60s CPU Load Area Graph
    chart = Gtk.DrawingArea()
    chart.set_size_request(524, 108)
    chart.connect('draw', lambda a, cr: (
        _draw_area_chart(
            cr, a.get_allocated_width(), a.get_allocated_height(), history, colors,
            title='TOTAL UTILIZATION  ·  60s',
            right_badge=(f'PEAK {max(history):.0f}%' if history else 'SAMPLING…'),
        ) or False
    ))
    box.pack_start(chart, False, False, 0)

    # 3. Per-Core Live Column Spectrum
    cores_area = Gtk.DrawingArea()
    cores_area.set_size_request(524, 112)

    def draw_cores(area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _rrect(cr, 0, 0, w, h, 18)
        _ink(cr, raised, 0.94)
        cr.fill_preserve()
        _ink(cr, fg, 0.06)
        cr.set_line_width(1)
        cr.stroke()

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        _ink(cr, muted, 0.85)
        cr.move_to(14, 19)
        cr.show_text(f'PER-THREAD LOAD  ·  {len(core_names)} LOGICAL CORES')

        if not core_names:
            return False
        pad_x = 14
        gap = 6
        bar_w = max(8, (w - 2 * pad_x - gap * (len(core_names) - 1)) / len(core_names))
        bar_top, bar_h = 34, h - 56
        for i, name in enumerate(core_names):
            val = state['cores'].get(name, 0.0)
            bx = pad_x + i * (bar_w + gap)
            _rrect(cr, bx, bar_top, bar_w, bar_h, min(6, bar_w / 2))
            _ink(cr, surface, 0.9)
            cr.fill()
            fill_h = max(4, bar_h * min(100, val) / 100.0)
            _rrect(cr, bx, bar_top + bar_h - fill_h, bar_w, fill_h, min(6, bar_w / 2))
            _ink(cr, accent, 0.35 + 0.65 * min(1.0, val / 100.0))
            cr.fill()

            cr.set_font_size(8.5)
            lbl = name.replace('cpu', 'C')
            ext = cr.text_extents(lbl)
            _ink(cr, muted, 0.85)
            cr.move_to(bx + bar_w / 2 - ext.width / 2 - ext.x_bearing, h - 8)
            cr.show_text(lbl)

            if bar_w >= 22:
                pct = f'{val:.0f}'
                ext2 = cr.text_extents(pct)
                _ink(cr, fg if val >= 35 else muted, 0.9)
                cr.move_to(bx + bar_w / 2 - ext2.width / 2 - ext2.x_bearing, bar_top - 4)
                cr.show_text(pct)
        return False

    cores_area.connect('draw', draw_cores)
    box.pack_start(cores_area, False, False, 0)

    # 4. Top CPU Processes Card (comm + ticks only)
    procs_area = Gtk.DrawingArea()
    procs_area.set_size_request(524, 122)

    def draw_procs(area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _rrect(cr, 0, 0, w, h, 18)
        _ink(cr, raised, 0.94)
        cr.fill_preserve()
        _ink(cr, fg, 0.06)
        cr.set_line_width(1)
        cr.stroke()

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        _ink(cr, muted, 0.85)
        cr.move_to(14, 19)
        cr.show_text('TOP ACTIVE PROCESSES')

        rows = state['top']
        if not rows:
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(11.5)
            _ink(cr, muted)
            cr.move_to(14, 62)
            cr.show_text('Sampling process activity…')
            return False

        peak = max(1.0, rows[0][1])
        for i, (comm, pct) in enumerate(rows[:4]):
            ry = 34 + i * 21
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.5)
            name = comm[:22]
            _ink(cr, fg)
            cr.move_to(14, ry + 10)
            cr.show_text(name)

            bx, bw = 186, w - 260
            _rrect(cr, bx, ry + 3, bw, 7, 3.5)
            _ink(cr, surface, 0.9)
            cr.fill()
            _rrect(cr, bx, ry + 3, max(6, bw * min(1.0, pct / peak)), 7, 3.5)
            _ink(cr, accent, 0.9 - i * 0.14)
            cr.fill()

            val_txt = f'{pct:.1f}%'
            ext = cr.text_extents(val_txt)
            _ink(cr, accent if i == 0 else muted)
            cr.move_to(w - 14 - ext.x_advance, ry + 10)
            cr.show_text(val_txt)
        return False

    procs_area.connect('draw', draw_procs)
    box.pack_start(procs_area, False, False, 0)

    def update():
        try:
            after = cpu_snapshot(Path('/proc/stat').read_text())
            usage = cpu_usage(before[0], after)
            total_delta = max(1, after['cpu'][0] - before[0]['cpu'][0])
            before[0] = after

            proc_after = _proc_cpu_ticks()
            by_name = {}
            n_cores = max(1, len(core_names))
            for pid, (comm, ticks_now) in proc_after.items():
                prev = proc_before[0].get(pid)
                if prev and prev[0] == comm:
                    dticks = max(0, ticks_now - prev[1])
                    if dticks > 0:
                        pct = (dticks / total_delta) * 100.0 * n_cores
                        by_name[comm] = by_name.get(comm, 0.0) + pct
            proc_before[0] = proc_after

            favg, fmax = _cpu_freq_ghz()
            state.update(
                total=usage.get('cpu', 0.0),
                cores={k: usage.get(k, 0.0) for k in core_names},
                freq_avg=favg,
                freq_max=fmax,
                temp=_cpu_temp_c(),
                load=os.getloadavg(),
                uptime=int(float(Path('/proc/uptime').read_text().split()[0])),
                top=sorted(by_name.items(), key=lambda kv: kv[1], reverse=True)[:4],
            )
            history.append(state['total'])
            for area in (hero, chart, cores_area, procs_area):
                area.queue_draw()
        except (OSError, ValueError, KeyError):
            pass
        return True

    timer = GLib.timeout_add_seconds(1, update)
    window.connect('destroy', lambda *_: GLib.source_remove(timer))


def _build_memory_panel(box, window):
    """Dedicated RAM & Swap Telemetry Popup: stacked donut, breakdown bar, swap/disk cards, 60s pressure & top apps."""
    box.set_size_request(524, -1)
    colors = palettes.PALETTES[palettes.selected()]
    _, surface, raised, accent, fg, muted = colors

    ram_hist = deque(maxlen=60)
    swap_hist = deque(maxlen=60)
    state = {
        'mem': memory_breakdown(Path('/proc/meminfo').read_text()),
        'disk': shutil.disk_usage('/'),
        'top': _top_ram_processes(5),
    }

    # 1. Hero Memory Donut & Composition Legend
    hero = Gtk.DrawingArea()
    hero.set_size_request(524, 168)

    def draw_hero(area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        m = state['mem']
        total = m['total']
        apps_f = m['apps'] / total
        cache_f = min(1.0 - apps_f, (m['cache'] + m['buffers']) / total)
        pct = apps_f * 100.0

        _rrect(cr, 0, 0, w, h, 22)
        _ink(cr, raised, 0.96)
        cr.fill_preserve()
        _ink(cr, accent, 0.22)
        cr.set_line_width(1)
        cr.stroke()

        # Left multi-segment donut ring
        cx, cy, rad = 74, 72, 48
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        _ink(cr, surface, 0.92)
        cr.set_line_width(11)
        cr.arc(cx, cy, rad, 0, math.tau)
        cr.stroke()

        start = -math.pi / 2
        if apps_f > 0:
            _ink(cr, accent, 0.96)
            cr.set_line_width(11)
            cr.arc(cx, cy, rad, start, start + math.tau * apps_f)
            cr.stroke()
        if cache_f > 0.005:
            _ink(cr, accent, 0.34)
            cr.set_line_width(11)
            cr.arc(cx, cy, rad, start + math.tau * apps_f, start + math.tau * (apps_f + cache_f))
            cr.stroke()

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(24)
        p_txt = f'{pct:.0f}%'
        ext = cr.text_extents(p_txt)
        _ink(cr, fg)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy + 5)
        cr.show_text(p_txt)
        cr.set_font_size(10)
        g_txt = _fmt_gib(m['apps'])
        ext2 = cr.text_extents(g_txt)
        _ink(cr, accent)
        cr.move_to(cx - ext2.width / 2 - ext2.x_bearing, cy + 21)
        cr.show_text(g_txt)

        # Right side: headline + 4 color-coded legend rows
        rx = 148
        cr.set_font_size(10)
        _ink(cr, accent)
        cr.move_to(rx, 26)
        cr.show_text('SYSTEM MEMORY')

        cr.set_font_size(19)
        _ink(cr, fg)
        cr.move_to(rx, 50)
        cr.show_text(f"{_fmt_gib(m['apps'])}  /  {_fmt_gib(total)}")

        legend = [
            ('Active apps', _fmt_gib(m['apps']), accent, 0.96),
            ('Cache & buffers', _fmt_gib(m['cache'] + m['buffers']), accent, 0.38),
            ('Available', _fmt_gib(m['available']), fg, 0.55),
            ('Reclaimable slab', _fmt_gib(m['slab']), muted, 0.45),
        ]
        for i, (lbl, val, dot_c, dot_a) in enumerate(legend):
            col = i % 2
            row = i // 2
            lx = rx + col * 184
            ly = 74 + row * 28
            _ink(cr, dot_c, dot_a)
            cr.arc(lx + 4, ly - 3.5, 4, 0, math.tau)
            cr.fill()
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.5)
            _ink(cr, muted)
            cr.move_to(lx + 14, ly)
            cr.show_text(lbl)
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.5)
            _ink(cr, fg)
            cr.move_to(lx + 14, ly + 13)
            cr.show_text(val)

        # Bottom segmented composition pill bar inside hero
        bx, by, bw, bh = 18, h - 24, w - 36, 9
        cr.save()
        _rrect(cr, bx, by, bw, bh, 4.5)
        cr.clip()
        _ink(cr, surface, 0.95)
        cr.rectangle(bx, by, bw, bh)
        cr.fill()
        w_apps = bw * apps_f
        w_cache = bw * cache_f
        _ink(cr, accent, 0.96)
        cr.rectangle(bx, by, w_apps, bh)
        cr.fill()
        _ink(cr, accent, 0.36)
        cr.rectangle(bx + w_apps, by, w_cache, bh)
        cr.fill()
        cr.restore()
        return False

    hero.connect('draw', draw_hero)
    box.pack_start(hero, False, False, 0)

    # 2. Swap / ZRAM & Root Storage Side-by-Side Cards
    storage_row = Gtk.DrawingArea()
    storage_row.set_size_request(524, 72)

    def draw_swap_disk(area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        m = state['mem']
        d = state['disk']
        gap = 10
        cw = (w - gap) / 2
        swap_pct = (m['swap_used'] / m['swap_total'] * 100.0) if m['swap_total'] else 0.0
        disk_pct = (d.used / d.total * 100.0) if d.total else 0.0
        cards = [
            ('SWAP / ZRAM', f"{_fmt_gib(m['swap_used'])} / {_fmt_gib(m['swap_total'])}" if m['swap_total'] else 'Disabled', swap_pct),
            ('ROOT FILESYSTEM', f"{d.used / 2**30:.0f} / {d.total / 2**30:.0f} GiB", disk_pct),
        ]
        for i, (title, detail, pct) in enumerate(cards):
            cx = i * (cw + gap)
            _rrect(cr, cx, 0, cw, h, 18)
            _ink(cr, raised, 0.94)
            cr.fill_preserve()
            _ink(cr, fg, 0.06)
            cr.set_line_width(1)
            cr.stroke()

            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(9.5)
            _ink(cr, muted, 0.85)
            cr.move_to(cx + 14, 21)
            cr.show_text(title)

            pct_txt = f'{pct:.0f}%'
            ext = cr.text_extents(pct_txt)
            _ink(cr, accent)
            cr.move_to(cx + cw - 14 - ext.x_advance, 21)
            cr.show_text(pct_txt)

            cr.set_font_size(12.5)
            _ink(cr, fg)
            cr.move_to(cx + 14, 42)
            cr.show_text(detail)

            _rrect(cr, cx + 14, 52, cw - 28, 7, 3.5)
            _ink(cr, surface, 0.92)
            cr.fill()
            if pct > 0:
                _rrect(cr, cx + 14, 52, max(7, (cw - 28) * min(100, pct) / 100.0), 7, 3.5)
                _ink(cr, accent, 0.92)
                cr.fill()
        return False

    storage_row.connect('draw', draw_swap_disk)
    box.pack_start(storage_row, False, False, 0)

    # 3. 60s Memory Pressure Chart (RAM solid + Swap dashed)
    chart = Gtk.DrawingArea()
    chart.set_size_request(524, 100)
    chart.connect('draw', lambda a, cr: (
        _draw_area_chart(
            cr, a.get_allocated_width(), a.get_allocated_height(), ram_hist, colors,
            secondary=swap_hist,
            title='MEMORY PRESSURE  ·  60s (DASHED = SWAP)',
            right_badge=(f"{ram_hist[-1]:.0f}% USED" if ram_hist else 'LIVE'),
        ) or False
    ))
    box.pack_start(chart, False, False, 0)

    # 4. Top Memory Consumers Card (comm + RSS only)
    procs_area = Gtk.DrawingArea()
    procs_area.set_size_request(524, 140)

    def draw_top_ram(area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        _rrect(cr, 0, 0, w, h, 18)
        _ink(cr, raised, 0.94)
        cr.fill_preserve()
        _ink(cr, fg, 0.06)
        cr.set_line_width(1)
        cr.stroke()

        cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.5)
        _ink(cr, muted, 0.85)
        cr.move_to(14, 19)
        cr.show_text('TOP MEMORY CONSUMERS (RSS)')

        rows = state['top']
        if not rows:
            return False
        peak = max(1, rows[0][1])
        for i, (comm, rss) in enumerate(rows[:5]):
            ry = 34 + i * 20
            cr.select_font_face('Google Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(11.5)
            _ink(cr, fg)
            cr.move_to(14, ry + 10)
            cr.show_text(comm[:22])

            bx, bw = 186, w - 266
            _rrect(cr, bx, ry + 3, bw, 7, 3.5)
            _ink(cr, surface, 0.9)
            cr.fill()
            _rrect(cr, bx, ry + 3, max(6, bw * min(1.0, rss / peak)), 7, 3.5)
            _ink(cr, accent, 0.94 - i * 0.12)
            cr.fill()

            val_txt = _fmt_gib(rss)
            ext = cr.text_extents(val_txt)
            _ink(cr, accent if i == 0 else muted)
            cr.move_to(w - 14 - ext.x_advance, ry + 10)
            cr.show_text(val_txt)
        return False

    procs_area.connect('draw', draw_top_ram)
    box.pack_start(procs_area, False, False, 0)

    def update():
        try:
            m = memory_breakdown(Path('/proc/meminfo').read_text())
            state['mem'] = m
            state['disk'] = shutil.disk_usage('/')
            state['top'] = _top_ram_processes(5)
            ram_hist.append(m['apps'] / m['total'] * 100.0)
            swap_hist.append((m['swap_used'] / m['swap_total'] * 100.0) if m['swap_total'] else 0.0)
            for area in (hero, storage_row, chart, procs_area):
                area.queue_draw()
        except (OSError, ValueError, KeyError):
            pass
        return True

    update()
    timer = GLib.timeout_add_seconds(1, update)
    window.connect('destroy', lambda *_: GLib.source_remove(timer))


def add_stats(box, window, focus='cpu'):
    if focus == 'memory':
        _build_memory_panel(box, window)
    else:
        _build_cpu_panel(box, window)
