"""Inline Waybar editor. The preview and all drag operations use one draft."""
import copy
import json
import settings_backend as backend

ZONES = ('modules-left', 'modules-center', 'modules-right')
GROUPS = ('group/workspaces', 'group/date-weather')
TABS = {'panel': 'Panel', **{g: backend.SECTIONS[g] for g in GROUPS}}


def layout(data):
    sections = [*ZONES, *(g for g in GROUPS if g in data)]
    return {'position': data.get('position', 'top'),
            **{zone: backend.module_list(data, zone) for zone in sections}}


def lanes(tab):
    return (*ZONES, 'hidden') if tab == 'panel' else (tab, 'hidden:' + tab)


def make_draft(data):
    draft = layout(data)
    for tab in TABS:
        if tab != 'panel' and tab not in draft:
            continue
        *zones, hidden = lanes(tab)
        pool = dict.fromkeys(name for zone in zones for name in backend.candidates(data, zone))
        draft[hidden] = [name for name in pool if not any(name in draft[z] for z in zones)]
    return draft


def move(draft, source, index, target, position):
    if not any(source in lanes(tab) and target in lanes(tab) for tab in TABS):
        raise ValueError('Unknown panel zone')
    if not 0 <= index < len(draft[source]):
        raise ValueError('Module is no longer available')
    name = draft[source].pop(index)
    if source == target and index < position:
        position -= 1
    draft[target].insert(max(0, min(position, len(draft[target]))), name)


def save(original, draft):
    data = backend.read_bar()
    if layout(data) != original:
        raise ValueError('The panel changed elsewhere. Cancel to reload it.')
    for zone in (*ZONES, *GROUPS):
        if zone not in original or draft[zone] == original[zone]:
            continue
        names = draft[zone]
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError('Invalid module list')
        if zone in GROUPS:
            data[zone]['modules'] = list(names)
        else:
            data[zone] = list(names)
    moved = draft['position'] != original['position']
    if moved:
        backend.position_bar(data, draft['position'])
    backend.write_bar(data, restart=moved)


# Representative faces only: the preview never runs module commands.
FACES = {
    'custom/power': '', 'custom/settings': '', 'custom/space': '󰌨', 'custom/session': '',
    'group/media': '', 'clock#date': '24', 'clock#time': '10:08', 'custom/weather': '16°',
    'cpu': '', 'memory': '󰍛', 'custom/ssh': '', 'custom/github': '', 'custom/activity': '󰔟',
    'custom/keys': '', 'tray': '⠿', 'hyprland/language': 'EN', 'custom/vpn': '', 'network': '',
    'bluetooth': '', 'custom/wireless-battery': '', 'custom/mic-indicator': '•',
    'pulseaudio#microphone': '', 'pulseaudio': '', 'backlight': '', 'battery': '',
    'custom/recording': '●', 'custom/notifications': '',
    **{f'custom/ws{i}': str(i % 10) for i in range(1, 11)},
}


def preview_groups(draft):
    return [[child for name in draft[zone] if name != 'cffi/let-motion'
             for child in (draft[name] if name in GROUPS and name in draft else [name])]
            for zone in ZONES]


def nearest_edge(x, y, width, height):
    distances = {'left': x, 'right': width - x, 'top': y, 'bottom': height - y}
    return min(distances, key=distances.get)


def draw_preview(area, cr, draft, colors, highlight):
    import gi
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Pango, PangoCairo
    from widgets import color, rounded
    _, surface, raised, accent, text, muted = colors
    w, h = area.get_allocated_width(), area.get_allocated_height()
    edge = draft['position']
    vertical = edge in ('left', 'right')

    def box(x, y, width, height, radius, shade, alpha=1):
        rounded(cr, x, y, width, height, radius)
        color(cr, shade, alpha)
        cr.fill()

    cr.save()
    rounded(cr, 0, 0, w, h, 16)
    cr.clip()
    color(cr, surface)
    cr.paint()
    # Layered wallpaper and two sample windows make the occupied edge clear.
    for scale in (1.2, .95, .7):
        cr.arc(w * .85, h * 1.4, h * scale, 0, 6.284)
        color(cr, accent, .08)
        cr.fill()
    for x, y in ((.40, .25), (.29, .38)):
        box(w*x, h*y, w*.31, h*.37, 10, raised)
        box(w*x+10, h*y+10, w*.08, 4, 2, accent, .6)
        for i in range(3):
            box(w*x+10, h*y+24+i*8, w*(.22-.04*i), 3, 2, muted, .17)

    groups = preview_groups(draft)
    length = (h if vertical else w) - 16
    # Allocate proportional lengths, keeping the center capsule centered when it fits.
    def units(name):
        return 2 if name == 'clock#time' or (vertical and name in ('cpu', 'memory')) else 1
    counts = [sum(map(units, group)) for group in groups]
    step = min(16, max(1, (length-36) / max(1, sum(counts))))
    sizes = [n*step+6 if n else 0 for n in counts]
    middle = max(sizes[0]+8, min((length-sizes[1])/2, length-sizes[2]-sizes[1]-8))
    thickness = 18 if vertical else 22
    offset = 7 if edge in ('top', 'left') else (w if vertical else h) - thickness - 7
    layout = area.create_pango_layout('')
    font = Pango.FontDescription('Symbols Nerd Font Mono, Noto Sans Bold')
    font.set_absolute_size(11 * Pango.SCALE)
    layout.set_font_description(font)
    layout.set_alignment(Pango.Alignment.CENTER)
    for start, size, group in zip((0, middle, length-sizes[2]), sizes, groups):
        if not group:
            continue
        pos = start+8
        rect = (offset, pos, thickness, size) if vertical else (pos, offset, size, thickness)
        box(*rect, 11, raised)
        box(*rect, 11, accent, .13)
        pos += 3
        for name in group:
            span = units(name)*step
            along, cross = pos+span/2, offset+thickness/2
            x, y = (cross, along) if vertical else (along, cross)
            active = name in ('custom/power', 'custom/ws1', 'clock#time') or name == highlight
            if highlight in GROUPS and name in draft.get(highlight, []):
                active = True
            if active:
                width, height = (thickness-4, span) if vertical else (span, thickness-4)
                box(x-width/2, y-height/2, width, height, 7, accent)
            face = FACES.get(name, '•')
            if vertical:
                face = {'clock#time': '10\n08', 'cpu': '\n8%', 'memory': '󰍛\n41%'}.get(name, face)
            layout.set_text(face, -1)
            tw, th = layout.get_pixel_size()
            cr.save()
            cr.translate(x, y)
            scale = min(1, max(.5, span-1)/max(1, th if vertical else tw),
                        (thickness-4)/max(1, tw if vertical else th))
            cr.scale(scale, scale)
            cr.move_to(-tw/2, -th/2)
            color(cr, surface if active else text)
            PangoCairo.show_layout(cr, layout)
            cr.restore()
            pos += span
    cr.restore()


def build(app):
    from gi.repository import Gtk, Gdk, GLib, Pango
    data = backend.read_bar()
    original = layout(data)
    draft = make_draft(data)
    selected = None
    targets = [Gtk.TargetEntry.new('application/x-let-panel-module', Gtk.TargetFlags.SAME_APP, 0)]
    preview_card, body = app.card(pad=12, spacing=10)
    app.content.pack_start(preview_card, False, False, 0)
    preview = Gtk.DrawingArea(height_request=226)
    preview.get_accessible().set_name('Waybar placement preview')
    preview.set_tooltip_text('Drag the panel or click near an edge to dock it there.')
    body.pack_start(preview, False, False, 0)
    preview.connect('draw', lambda a, cr: draw_preview(a, cr, draft, app.colors,
                    draft[selected[0]][selected[1]] if selected else None))
    edges = Gtk.Box(spacing=5, homogeneous=True)
    body.pack_start(edges, False, False, 0)
    edge_buttons = {}
    tabs = Gtk.Box(spacing=5, homogeneous=True)
    tabs.get_style_context().add_class('section-tabs')
    app.content.pack_start(tabs, False, False, 0)
    tab_buttons = {}
    board = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    app.content.pack_start(board, False, False, 0)
    actions = Gtk.Box(spacing=8)
    hint = app.label('', 'row-desc')
    actions.pack_start(hint, True, True, 0)
    cancel = app.button('Cancel', lambda *_: app.show_page('waybar'), 'pill-btn')

    def commit(*_):
        snapshot = copy.deepcopy(draft)
        app.work(lambda: save(original, snapshot), 'Panel layout saved.', failed=lambda error: hint.set_text(error))

    apply = app.button('Save', commit, 'primary-btn')
    actions.pack_start(cancel, False, False, 0)
    actions.pack_start(apply, False, False, 0)
    app.content.pack_start(actions, False, False, 0)

    def destination(button, zone, index, end=False):
        def marker(widget, context, x, y, stamp):
            after = not end and x >= widget.get_allocated_width()/2
            ctx = widget.get_style_context()
            (ctx.add_class if after else ctx.remove_class)('insert-after')
            return False

        def drop(widget, context, x, y, selection, info, stamp):
            source, number = json.loads(selection.get_data().decode())
            place = index + int(not end and x >= widget.get_allocated_width()/2)
            move(draft, source, number, zone, place)
            GLib.idle_add(render)

        button.drag_dest_set(Gtk.DestDefaults.ALL, targets, Gdk.DragAction.MOVE)
        button.connect('drag-motion', marker)
        button.connect('drag-data-received', drop)

    def click(button, zone, index):
        nonlocal selected
        if selected:
            move(draft, *selected, zone, index)
            render()
        elif index < len(draft[zone]):
            selected = (zone, index)
            button.get_style_context().add_class('picked')
            hint.set_text('Click a module to insert before it, or + to append.')
            preview.queue_draw()

    def lane(zone, title):
        card, inner = app.card(pad=10, spacing=4)
        card.get_style_context().add_class('panel-zone')
        board.pack_start(card, False, False, 0)
        inner.pack_start(app.label(title, 'eyebrow'), False, False, 0)
        flow = Gtk.FlowBox(column_spacing=4, row_spacing=4, min_children_per_line=1,
                           max_children_per_line=12, selection_mode=Gtk.SelectionMode.NONE)
        flow.get_style_context().add_class('panel-lane')
        inner.pack_start(flow, False, False, 0)
        for index, name in enumerate(draft[zone]):
            title = backend.LABELS.get(name, name.replace('custom/ws', 'Workspace '))
            button = app.button('⠿  ' + title, lambda b, i=index: click(b, zone, i), 'panel-module')
            label = button.get_child()
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_max_width_chars(21)
            button.set_tooltip_text(title)
            button.get_accessible().set_name(title)
            button.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.MOVE)
            button.connect('drag-data-get', lambda w, c, s, i, t, n=index:
                           s.set(s.get_target(), 8, json.dumps([zone, n]).encode()))
            destination(button, zone, index)
            flow.add(button)
        end = app.button('＋' if draft[zone] else 'Drop here', lambda b: click(b, zone, len(draft[zone])), 'panel-module')
        end.get_style_context().add_class('panel-end')
        end.set_tooltip_text('Move to the end of this section')
        destination(end, zone, len(draft[zone]), True)
        flow.add(end)
        # Drops on empty space, including the rest of the Hidden card, append.
        destination(card, zone, len(draft[zone]), True)

    def render():
        nonlocal selected
        if not board.get_parent():
            return False
        selected = None
        for child in board.get_children():
            child.destroy()
        for buttons, active in ((edge_buttons, draft['position']), (tab_buttons, app.panel_section)):
            for key, button in buttons.items():
                ctx = button.get_style_context()
                (ctx.add_class if key == active else ctx.remove_class)('active-pill')
        if app.panel_section == 'panel':
            vertical = draft['position'] in ('left', 'right')
            titles = ('Top', 'Center', 'Bottom') if vertical else ('Left', 'Center', 'Right')
        else:
            titles = (TABS[app.panel_section],)
        for zone, title in zip(lanes(app.panel_section), (*titles, 'Hidden')):
            lane(zone, title)
        dirty = any(draft[key] != value for key, value in original.items())
        cancel.set_sensitive(dirty)
        apply.set_sensitive(dirty)
        hint.set_text('Unsaved layout' if dirty else 'Drag a module or click to select it.')
        preview.queue_draw()
        board.show_all()
        return False

    def dock(edge):
        if draft['position'] != edge:
            draft['position'] = edge
            render()

    def pointer(area, event):
        if event.type == Gdk.EventType.BUTTON_PRESS:
            if event.button != 1:
                return False
        elif not event.state & Gdk.ModifierType.BUTTON1_MASK:
            return False
        dock(nearest_edge(event.x, event.y, area.get_allocated_width(), area.get_allocated_height()))
        return True

    preview.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
    preview.connect('button-press-event', pointer)
    preview.connect('motion-notify-event', pointer)
    for edge in backend.WAYBAR_POSITIONS:
        button = app.button(edge.title(), lambda _, e=edge: dock(e), 'pill-btn')
        edges.pack_start(button, True, True, 0)
        edge_buttons[edge] = button

    def select(tab):
        app.panel_section = tab
        render()

    for tab, title in TABS.items():
        if tab != 'panel' and tab not in draft:
            continue
        button = app.button(title, lambda _, t=tab: select(t), 'pill-btn')
        tabs.pack_start(button, True, True, 0)
        tab_buttons[tab] = button
    select(app.panel_section if app.panel_section in tab_buttons else 'panel')
