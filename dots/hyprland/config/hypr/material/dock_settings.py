"""Dock configuration page and live interactive preview for Let Settings."""
import math
import threading

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango

import dock
import dock_config
import typing_sound
import wallpaper_library as wallpapers
import widgets as widget

POSITION_LABELS = (
    ('bottom', 'Bottom'),
    ('top', 'Top'),
    ('left', 'Left'),
    ('right', 'Right'),
)
AUTOHIDE_LABELS = (
    ('never', 'Always visible'),
    ('smart', 'Smart hide'),
    ('always', 'Auto-hide'),
)
CLICK_LABELS = (
    ('cycle', 'Cycle open windows'),
    ('picker', 'Open window picker'),
    ('focus', 'Focus most recent'),
)


def _lookup_pixbuf(entry, size):
    theme = Gtk.IconTheme.get_default()
    if theme is None:
        return None
    candidates = []
    if entry and entry.icon is not None:
        candidates.append(entry.icon)
    if entry:
        names = [entry.desktop_id, entry.desktop_id.casefold(), entry.desktop_id.split('.')[-1].casefold()]
        if entry.wm_class:
            names.append(entry.wm_class.casefold())
        candidates.append(Gio.ThemedIcon.new_from_names([n for n in names if n]))
    for cand in candidates:
        info = theme.lookup_by_gicon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
        if info:
            try:
                return info.load_icon()
            except GLib.Error:
                pass
    return None


def _make_icon_widget(entry, size=26):
    pb = _lookup_pixbuf(entry, size)
    if pb is not None:
        return Gtk.Image.new_from_pixbuf(pb)
    img = Gtk.Image.new_from_icon_name('application-x-executable', Gtk.IconSize.LARGE_TOOLBAR)
    img.set_pixel_size(size)
    return img


def build_page(app):
    """Build the full Serpantinum-style Dock settings page inside Let Settings."""
    app.heading(
        'Dock',
        'Application dock with edge attachment, smart auto-hide, visual tuning and pinned apps.',
    )

    catalog = dock_config.installed_catalog()
    state = {
        'config': dock_config.load(catalog=catalog),
        'debounce_id': None,
        'save_seq': 0,
        'hover_index': None,
        'preview_layout': None,
        'preview_transform': (0.0, 0.0, 1.0),
    }
    pixbuf_cache = {}
    monitors, _ = app.read_monitors()

    # Load wallpaper once for the miniature desktop stage.
    wp_path = wallpapers.STATE / 'current.png'
    if not wp_path.exists():
        wp_path = wallpapers.DEFAULT
    wp_pixbuf = None
    try:
        wp_pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(wp_path), 1100, 700, True)
    except GLib.Error:
        pass

    def preview_icon_resolver(item, draw_px):
        key = (item.get('id'), draw_px)
        if key in pixbuf_cache:
            return pixbuf_cache[key]
        entry = dock_config.resolve_app(item.get('desktop_id') or item.get('id'), catalog)
        pb = _lookup_pixbuf(entry, max(24, int(draw_px * 2)))
        if pb is None:
            pixbuf_cache[key] = None
            return None

        def painter(cr, x, y, size, img=pb):
            pw, ph = img.get_width(), img.get_height()
            if pw <= 0 or ph <= 0:
                return
            cr.save()
            factor = min(size / pw, size / ph)
            cr.translate(x + (size - pw * factor) / 2.0, y + (size - ph * factor) / 2.0)
            cr.scale(factor, factor)
            Gdk.cairo_set_source_pixbuf(cr, img, 0, 0)
            cr.paint()
            cr.restore()

        pixbuf_cache[key] = painter
        return painter

    def preview_items():
        cfg = state['config']
        pinned_ids = cfg.get('pinned') or []
        shown_pinned = pinned_ids[:7]
        items = []
        for idx, pid in enumerate(shown_pinned):
            entry = dock_config.resolve_app(pid, catalog)
            windows = [{'address': f'0x{idx + 1:x}', 'workspace': 1, 'focused': idx == 0}] if idx in (0, 1) else []
            items.append({
                'id': pid,
                'desktop_id': pid,
                'name': entry.name if entry else dock_config.pretty_name(pid),
                'wm_class': (entry.wm_class or pid) if entry else pid,
                'icon': entry.icon if entry else None,
                'pinned': True,
                'section': 'pinned',
                'windows': windows,
                'active': idx == 0,
            })
        if cfg.get('show_running', True):
            sample = next(
                (e for e in catalog.values()
                 if e.should_show and not any(p.casefold() == e.desktop_id.casefold() for p in pinned_ids)),
                None,
            )
            items.append({
                'id': sample.desktop_id if sample else 'preview-running',
                'desktop_id': sample.desktop_id if sample else None,
                'name': sample.name if sample else 'Active app',
                'wm_class': sample.wm_class if sample else 'app',
                'icon': sample.icon if sample else None,
                'pinned': False,
                'section': 'running',
                'windows': [{'address': '0x99', 'workspace': 2, 'focused': False}],
                'active': False,
            })
        return items

    def summary_text(cfg):
        pos = dict(POSITION_LABELS).get(cfg['position'], cfg['position'])
        attach = 'Floating pill' if cfg['floating'] else 'Edge-attached'
        hide = dict(AUTOHIDE_LABELS).get(cfg['autohide'], cfg['autohide'])
        return f'{pos} · {attach} · {hide} · {len(cfg["pinned"])} pinned'

    # --- Hero Live Preview Card ---
    hero_card, hero_inner = app.card(pad=14, spacing=12)
    stage = Gtk.DrawingArea()
    stage.set_size_request(-1, 224)
    stage.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)

    def draw_preview(area, cr):
        aw, ah = area.get_allocated_width(), area.get_allocated_height()
        cfg = state['config']
        widget.rounded(cr, 0, 0, aw, ah, 16)
        cr.clip()

        # Wallpaper background.
        if wp_pixbuf is not None:
            factor = max(aw / wp_pixbuf.get_width(), ah / wp_pixbuf.get_height())
            cr.save()
            cr.translate((aw - wp_pixbuf.get_width() * factor) / 2.0, (ah - wp_pixbuf.get_height() * factor) / 2.0)
            cr.scale(factor, factor)
            Gdk.cairo_set_source_pixbuf(cr, wp_pixbuf, 0, 0)
            cr.paint()
            cr.restore()
            cr.set_source_rgba(0, 0, 0, 0.22)
            cr.paint()
        else:
            widget.color(cr, app.colors[1])
            cr.paint()

        # Subtle miniature Waybar silhouette at top (unless dock is at top).
        if cfg['position'] != 'top':
            bar_w = min(aw - 40, aw * 0.72)
            bar_x = (aw - bar_w) / 2.0
            widget.rounded(cr, bar_x, 10, bar_w, 12, 6)
            widget.color(cr, app.colors[1], 0.72)
            cr.fill()

        # Render the dock itself using the exact live renderer.
        items = preview_items()
        pos = cfg['position']
        horizontal = pos in ('bottom', 'top')
        layout = dock.compute_layout(cfg, items, max_main=960 if horizontal else 620)
        state['preview_layout'] = layout

        max_w = aw - 24
        max_h = ah - 24
        scale = min(1.0, max_w / max(1, layout['win_w']), max_h / max(1, layout['win_h']))
        dw = layout['win_w'] * scale
        dh = layout['win_h'] * scale
        if pos == 'bottom':
            ox, oy = (aw - dw) / 2.0, ah - dh
        elif pos == 'top':
            ox, oy = (aw - dw) / 2.0, 0.0
        elif pos == 'left':
            ox, oy = 0.0, (ah - dh) / 2.0
        else:
            ox, oy = aw - dw, (ah - dh) / 2.0
        state['preview_transform'] = (ox, oy, scale)

        hover_scales = {}
        h_idx = state['hover_index']
        if h_idx is not None and cfg.get('hover_zoom', True):
            hover_scales[h_idx] = 1.16
            if h_idx > 0:
                hover_scales[h_idx - 1] = 1.06
            if h_idx + 1 < len(layout['slots']):
                hover_scales[h_idx + 1] = 1.06

        cr.save()
        cr.translate(ox, oy)
        cr.scale(scale, scale)
        if not cfg['enabled']:
            cr.push_group()
            dock.draw_dock(cr, layout, cfg, app.colors, preview_icon_resolver)
            cr.pop_group_to_source()
            cr.paint_with_alpha(0.32)
        else:
            dock.draw_dock(
                cr,
                layout,
                cfg,
                app.colors,
                preview_icon_resolver,
                hover_scales=hover_scales,
                hovered_index=h_idx,
            )
        cr.restore()

        if not cfg['enabled']:
            badge_w, badge_h = 136, 30
            bx, by = (aw - badge_w) / 2.0, (ah - badge_h) / 2.0
            widget.rounded(cr, bx, by, badge_w, badge_h, 15)
            widget.color(cr, app.colors[1], 0.90)
            cr.fill()
            cr.select_font_face('Google Sans', 0, 1)
            cr.set_font_size(12)
            ext = cr.text_extents('Dock disabled')
            widget.color(cr, app.colors[4])
            cr.move_to(bx + (badge_w - ext.width) / 2.0 - ext.x_bearing,
                       by + (badge_h - ext.height) / 2.0 - ext.y_bearing)
            cr.show_text('Dock disabled')
        return False

    def on_preview_motion(_, event):
        layout = state['preview_layout']
        if not layout or not state['config']['enabled']:
            return False
        ox, oy, scale = state['preview_transform']
        if scale <= 0:
            return False
        lx = (event.x - ox) / scale
        ly = (event.y - oy) / scale
        found = None
        for idx, slot in enumerate(layout['slots']):
            sx, sy, sw, sh = slot['rect']
            if sx <= lx <= sx + sw and sy <= ly <= sy + sh:
                found = idx
                break
        if found != state['hover_index']:
            state['hover_index'] = found
            stage.queue_draw()
        return False

    def on_preview_leave(*_):
        if state['hover_index'] is not None:
            state['hover_index'] = None
            stage.queue_draw()
        return False

    stage.connect('draw', draw_preview)
    stage.connect('motion-notify-event', on_preview_motion)
    stage.connect('leave-notify-event', on_preview_leave)
    hero_inner.pack_start(stage, False, False, 0)

    hero_bar = Gtk.Box(spacing=12)
    status_pill = Gtk.Label(label='Active' if state['config']['enabled'] else 'Off')
    status_pill.get_style_context().add_class('badge-pill')
    status_pill.set_valign(Gtk.Align.CENTER)
    summary_lbl = app.label(summary_text(state['config']), 'row-desc')
    summary_lbl.set_valign(Gtk.Align.CENTER)
    hero_bar.pack_start(status_pill, False, False, 0)
    hero_bar.pack_start(summary_lbl, True, True, 0)

    enable_sw = app.switch(state['config']['enabled'])
    reset_btn = app.button('Reset defaults', lambda *_: reset_all())
    hero_bar.pack_end(enable_sw, False, False, 0)
    hero_bar.pack_end(reset_btn, False, False, 0)
    hero_inner.pack_start(hero_bar, False, False, 0)
    app.content.pack_start(hero_card, False, False, 0)

    dependent_controls = {}

    def refresh_ui_state():
        cfg = state['config']
        status_pill.set_text('Active' if cfg['enabled'] else 'Off')
        summary_lbl.set_text(summary_text(cfg))
        if 'delay_scale' in dependent_controls:
            dependent_controls['delay_scale'].set_sensitive(cfg['autohide'] != 'never')
        if 'exclusive_sw' in dependent_controls:
            dependent_controls['exclusive_sw'].set_sensitive(cfg['autohide'] == 'never')
        if 'margin_scale' in dependent_controls:
            dependent_controls['margin_scale'].set_sensitive(bool(cfg['floating']))
        stage.queue_draw()

    def commit_async(snapshot, message):
        state['save_seq'] += 1
        seq = state['save_seq']

        def worker():
            try:
                saved = dock_config.save(snapshot, catalog=catalog)
                outcome = dock_config.sync_service(saved)
                err = None
            except Exception as exc:
                outcome = None
                err = str(exc)

            def finish():
                if seq != state['save_seq'] or app.window is None:
                    return False
                if err:
                    app.status.set_text('Could not update dock: ' + err)
                else:
                    suffix = f' ({outcome})' if outcome in ('started', 'stopped') else ''
                    app.status.set_text(message + suffix)
                return False

            GLib.idle_add(finish)

        threading.Thread(target=worker, daemon=True).start()

    def apply_change(changes, message='Dock updated.', debounce_ms=0):
        state['config'] = dock_config.normalize({**state['config'], **changes}, catalog=catalog)
        refresh_ui_state()
        snapshot = dict(state['config'])
        snapshot['pinned'] = list(snapshot['pinned'])
        if state['debounce_id'] is not None:
            GLib.source_remove(state['debounce_id'])
            state['debounce_id'] = None
        if debounce_ms > 0:
            def _fire():
                state['debounce_id'] = None
                commit_async(snapshot, message)
                return False
            state['debounce_id'] = GLib.timeout_add(debounce_ms, _fire)
        else:
            commit_async(snapshot, message)

    def reset_all():
        def task():
            saved = dock_config.reset(catalog=catalog)
            dock_config.sync_service(saved)
            return saved
        app.work(task, 'Dock reset to defaults.')

    enable_sw.connect(
        'state-set',
        lambda _w, active: apply_change({'enabled': bool(active)}, 'Dock enabled.' if active else 'Dock disabled.') or False,
    )

    # Helper for pill button group rows.
    def pill_group(options, active_key, on_select):
        box = Gtk.Box(spacing=6)
        buttons = {}

        def choose(key):
            typing_sound.play('button')
            for k, btn in buttons.items():
                ctx = btn.get_style_context()
                if k == key:
                    ctx.add_class('active-pill')
                else:
                    ctx.remove_class('active-pill')
            on_select(key)

        for key, label in options:
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class('pill-btn')
            if key == active_key:
                btn.get_style_context().add_class('active-pill')
            btn.connect('clicked', lambda _, k=key: choose(k))
            buttons[key] = btn
            box.pack_start(btn, False, False, 0)
        return box

    def slider_control(key, low, high, step, fmt, message):
        wrap = Gtk.Box(spacing=10)
        val_lbl = Gtk.Label(label=fmt(state['config'][key]))
        val_lbl.get_style_context().add_class('badge-pill')
        val_lbl.set_size_request(62, -1)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, step)
        scale.set_draw_value(False)
        scale.set_size_request(190, -1)
        scale.set_value(state['config'][key])

        def on_changed(s):
            val = int(round(s.get_value()))
            val_lbl.set_text(fmt(val))
            apply_change({key: val}, message, debounce_ms=140)

        scale.connect('value-changed', on_changed)
        wrap.pack_start(scale, False, False, 0)
        wrap.pack_start(val_lbl, False, False, 0)
        return wrap, scale

    # --- Placement & Behavior Card ---
    place_card = app.blob()
    place_hdr = Gtk.Box()
    place_hdr.set_margin_start(16)
    place_hdr.set_margin_end(16)
    place_hdr.set_margin_top(14)
    place_hdr.set_margin_bottom(4)
    place_hdr.pack_start(app.label('Placement & behavior', 'card-title'), False, False, 0)
    place_card.pack_start(place_hdr, False, False, 0)

    pos_pills = pill_group(
        POSITION_LABELS,
        state['config']['position'],
        lambda key: apply_change({'position': key}, f'Dock moved to {key}.'),
    )
    place_card.pack_start(
        app.setting_row('Screen edge', 'Attach the dock to any side of the display.', controls=(pos_pills,)),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    style_pills = pill_group(
        (('floating', 'Floating pill'), ('attached', 'Edge-attached')),
        'floating' if state['config']['floating'] else 'attached',
        lambda key: apply_change({'floating': key == 'floating'}, 'Dock attachment style updated.'),
    )
    place_card.pack_start(
        app.setting_row(
            'Attachment style',
            'Float with outer padding or merge into the screen edge with concave shoulders.',
            controls=(style_pills,),
        ),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    hide_pills = pill_group(
        AUTOHIDE_LABELS,
        state['config']['autohide'],
        lambda key: apply_change({'autohide': key}, 'Dock visibility mode updated.'),
    )
    place_card.pack_start(
        app.setting_row(
            'Visibility',
            'Smart hide tucks the dock away only when a window overlaps it or enters fullscreen.',
            controls=(hide_pills,),
        ),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    delay_wrap, delay_scale = slider_control(
        'autohide_delay', 150, 3000, 50, lambda v: f'{v} ms', 'Auto-hide delay updated.'
    )
    dependent_controls['delay_scale'] = delay_scale
    place_card.pack_start(
        app.setting_row('Auto-hide delay', 'Wait time after the pointer leaves before sliding away.', controls=(delay_wrap,)),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    ontop_sw = app.switch(state['config']['on_top'])
    ontop_sw.connect(
        'state-set',
        lambda _w, active: apply_change({'on_top': bool(active)}, 'Dock layer updated.') or False,
    )
    place_card.pack_start(
        app.setting_row('Keep above windows', 'Render the dock on the top layer above normal windows.', controls=(ontop_sw,)),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    exclusive_sw = app.switch(state['config']['exclusive'])
    dependent_controls['exclusive_sw'] = exclusive_sw
    exclusive_sw.connect(
        'state-set',
        lambda _w, active: apply_change({'exclusive': bool(active)}, 'Exclusive zone updated.') or False,
    )
    place_card.pack_start(
        app.setting_row(
            'Reserve screen space',
            'Push tiled windows away from the dock when visibility is set to Always visible.',
            controls=(exclusive_sw,),
        ),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    mon_combo = Gtk.ComboBoxText()
    mon_combo.set_size_request(195, -1)
    mon_combo.append('all', 'All displays')
    mon_combo.append('primary', 'Primary display')
    known_mon = {'all', 'primary'}
    for mon in monitors:
        name = mon.get('name')
        if name and name not in known_mon:
            mon_combo.append(name, name)
            known_mon.add(name)
    cur_mon = state['config']['monitor']
    if cur_mon not in known_mon:
        mon_combo.append(cur_mon, cur_mon)
    mon_combo.set_active_id(cur_mon)
    mon_combo.connect(
        'changed',
        lambda c: apply_change({'monitor': c.get_active_id() or 'all'}, 'Dock display target updated.'),
    )
    place_card.pack_start(
        app.setting_row('Displays', 'Choose which monitors show the dock.', controls=(mon_combo,)),
        False, False, 0,
    )
    place_card.pack_start(app.divider(), False, False, 0)

    click_combo = Gtk.ComboBoxText()
    click_combo.set_size_request(195, -1)
    for key, label in CLICK_LABELS:
        click_combo.append(key, label)
    click_combo.set_active_id(state['config']['click_action'])
    click_combo.connect(
        'changed',
        lambda c: apply_change({'click_action': c.get_active_id() or 'cycle'}, 'Multi-window click behavior updated.'),
    )
    place_card.pack_start(
        app.setting_row('Multi-window click', 'Action when left-clicking an app with multiple open windows.', controls=(click_combo,)),
        False, False, 0,
    )
    app.content.pack_start(place_card, False, False, 0)

    # --- Appearance & Geometry Card ---
    look_card = app.blob()
    look_hdr = Gtk.Box()
    look_hdr.set_margin_start(16)
    look_hdr.set_margin_end(16)
    look_hdr.set_margin_top(14)
    look_hdr.set_margin_bottom(4)
    look_hdr.pack_start(app.label('Appearance & items', 'card-title'), False, False, 0)
    look_card.pack_start(look_hdr, False, False, 0)

    size_wrap, _ = slider_control('icon_size', 28, 64, 2, lambda v: f'{v} px', 'Dock icon size updated.')
    look_card.pack_start(app.setting_row('Icon size', 'App icon dimension in logical pixels.', controls=(size_wrap,)), False, False, 0)
    look_card.pack_start(app.divider(), False, False, 0)

    gap_wrap, _ = slider_control('spacing', 2, 20, 1, lambda v: f'{v} px', 'Dock spacing updated.')
    look_card.pack_start(app.setting_row('Icon spacing', 'Gap between adjacent items.', controls=(gap_wrap,)), False, False, 0)
    look_card.pack_start(app.divider(), False, False, 0)

    rad_wrap, _ = slider_control('radius', 8, 32, 1, lambda v: f'{v} px', 'Dock corner radius updated.')
    look_card.pack_start(app.setting_row('Corner radius', 'Roundness of the dock container.', controls=(rad_wrap,)), False, False, 0)
    look_card.pack_start(app.divider(), False, False, 0)

    margin_wrap, margin_scale = slider_control('edge_margin', 0, 28, 1, lambda v: f'{v} px', 'Dock edge margin updated.')
    dependent_controls['margin_scale'] = margin_scale
    look_card.pack_start(app.setting_row('Edge margin', 'Outer gap from the screen edge in floating mode.', controls=(margin_wrap,)), False, False, 0)
    look_card.pack_start(app.divider(), False, False, 0)

    for key, title, desc in (
        ('icon_tiles', 'Icon tile backgrounds', 'Draw subtle Material squircle tiles behind each application icon.'),
        ('hover_zoom', 'Hover magnification', 'Smoothly lift and enlarge icons when pointing at them.'),
        ('show_launcher', 'Application search button', 'Keep the Let launcher emblem at the start of the dock.'),
        ('show_running', 'Running applications', 'Show open unpinned applications after a divider.'),
        ('isolate_workspaces', 'Current workspace only', 'Filter running apps on each monitor to its active workspace.'),
    ):
        sw = app.switch(state['config'][key])
        sw.connect(
            'state-set',
            lambda _w, active, k=key, t=title: apply_change({k: bool(active)}, f'{t} updated.') or False,
        )
        look_card.pack_start(app.setting_row(title, desc, controls=(sw,)), False, False, 0)
        if key != 'isolate_workspaces':
            look_card.pack_start(app.divider(), False, False, 0)

    app.content.pack_start(look_card, False, False, 0)

    # --- Pinned Applications Card ---
    pin_card, pin_inner = app.card(pad=16, spacing=12)
    pin_top = Gtk.Box(spacing=10)
    pin_top.pack_start(app.label('Pinned applications', 'card-title'), False, False, 0)
    pin_count = Gtk.Label(label=f'{len(state["config"]["pinned"])} pinned')
    pin_count.get_style_context().add_class('badge-pill')
    pin_top.pack_end(pin_count, False, False, 0)
    pin_inner.pack_start(pin_top, False, False, 0)
    pin_inner.pack_start(
        app.label('Reorder, remove, or add installed desktop applications. You can also right-click any dock icon to pin or unpin it.', 'row-desc'),
        False, False, 0,
    )

    pinned_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    pin_inner.pack_start(pinned_list_box, False, False, 0)

    pin_inner.pack_start(app.divider(), False, False, 0)
    pin_inner.pack_start(app.label('Add application', 'row-title'), False, False, 0)

    search_entry = Gtk.SearchEntry(placeholder_text='Filter installed applications…')
    pin_inner.pack_start(search_entry, False, False, 0)

    add_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    pin_inner.pack_start(add_list_box, False, False, 0)

    visible_apps = sorted(
        (entry for entry in catalog.values() if entry.should_show),
        key=lambda e: e.name.casefold(),
    )

    def rebuild_pinned_lists():
        for child in pinned_list_box.get_children():
            child.destroy()
        pinned = state['config']['pinned']
        pin_count.set_text(f'{len(pinned)} pinned')
        if not pinned:
            pinned_list_box.pack_start(app.label('No pinned applications yet. Pick one below.', 'muted'), False, False, 0)
        for idx, pid in enumerate(pinned):
            entry = dock_config.resolve_app(pid, catalog)
            chip = Gtk.Box(spacing=10)
            chip.get_style_context().add_class('placed-chip')
            chip.set_border_width(8)
            chip.pack_start(_make_icon_widget(entry, 26), False, False, 0)

            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            labels.set_valign(Gtk.Align.CENTER)
            name_lbl = Gtk.Label(label=entry.name if entry else dock_config.pretty_name(pid), xalign=0)
            name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            name_lbl.get_style_context().add_class('row-title')
            id_lbl = Gtk.Label(label=pid, xalign=0)
            id_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            id_lbl.get_style_context().add_class('row-desc')
            labels.pack_start(name_lbl, False, False, 0)
            labels.pack_start(id_lbl, False, False, 0)
            chip.pack_start(labels, True, True, 0)

            up_btn = app.button('↑', lambda _, i=pid: reorder_pin(i, -1), 'icon-btn')
            up_btn.set_sensitive(idx > 0)
            down_btn = app.button('↓', lambda _, i=pid: reorder_pin(i, 1), 'icon-btn')
            down_btn.set_sensitive(idx < len(pinned) - 1)
            rm_btn = app.button('✕', lambda _, i=pid: remove_pin(i), 'icon-btn')
            rm_btn.set_tooltip_text('Unpin from dock')
            for btn in (up_btn, down_btn, rm_btn):
                btn.set_valign(Gtk.Align.CENTER)
                chip.pack_start(btn, False, False, 0)
            pinned_list_box.pack_start(chip, False, False, 0)
        pinned_list_box.show_all()
        rebuild_add_list()

    def rebuild_add_list(*_):
        for child in add_list_box.get_children():
            child.destroy()
        pinned_low = {p.casefold() for p in state['config']['pinned']}
        query = search_entry.get_text().strip().casefold()
        matches = []
        for entry in visible_apps:
            if entry.desktop_id.casefold() in pinned_low:
                continue
            if query:
                haystack = f'{entry.name} {entry.desktop_id} {entry.comment}'.casefold()
                if not all(word in haystack for word in query.split()):
                    continue
            matches.append(entry)
        limit = 16 if query else 6
        shown = matches[:limit]
        if not shown:
            msg = 'No matching applications.' if query else 'All installed applications are already pinned.'
            add_list_box.pack_start(app.label(msg, 'muted'), False, False, 0)
        for entry in shown:
            row = Gtk.Box(spacing=10)
            row.get_style_context().add_class('placed-chip')
            row.set_border_width(8)
            row.pack_start(_make_icon_widget(entry, 24), False, False, 0)
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            labels.set_valign(Gtk.Align.CENTER)
            name_lbl = Gtk.Label(label=entry.name, xalign=0)
            name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            name_lbl.get_style_context().add_class('row-title')
            sub_text = entry.comment or entry.desktop_id
            sub_lbl = Gtk.Label(label=sub_text, xalign=0)
            sub_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            sub_lbl.get_style_context().add_class('row-desc')
            labels.pack_start(name_lbl, False, False, 0)
            labels.pack_start(sub_lbl, False, False, 0)
            row.pack_start(labels, True, True, 0)
            pin_btn = app.button('Pin', lambda _, ident=entry.desktop_id: add_pin(ident), 'surface-btn')
            pin_btn.set_valign(Gtk.Align.CENTER)
            row.pack_end(pin_btn, False, False, 0)
            add_list_box.pack_start(row, False, False, 0)
        if len(matches) > limit:
            add_list_box.pack_start(
                app.label(f'Showing {limit} of {len(matches)} applications — type above to narrow down.', 'muted'),
                False, False, 0,
            )
        add_list_box.show_all()

    def add_pin(desktop_id):
        pinned = list(state['config']['pinned'])
        if not any(p.casefold() == desktop_id.casefold() for p in pinned):
            pinned.append(desktop_id)
            apply_change({'pinned': pinned}, 'Application pinned to dock.')
            rebuild_pinned_lists()

    def remove_pin(desktop_id):
        pinned = [p for p in state['config']['pinned'] if p.casefold() != desktop_id.casefold()]
        apply_change({'pinned': pinned}, 'Application unpinned from dock.')
        rebuild_pinned_lists()

    def reorder_pin(desktop_id, delta):
        pinned = list(state['config']['pinned'])
        idx = next((i for i, p in enumerate(pinned) if p.casefold() == desktop_id.casefold()), None)
        if idx is None:
            return
        target = max(0, min(len(pinned) - 1, idx + (-1 if delta < 0 else 1)))
        if target != idx:
            pinned[idx], pinned[target] = pinned[target], pinned[idx]
            apply_change({'pinned': pinned}, 'Pinned order updated.')
            rebuild_pinned_lists()

    search_entry.connect('search-changed', rebuild_add_list)
    app.content.pack_start(pin_card, False, False, 0)

    refresh_ui_state()
    rebuild_pinned_lists()
