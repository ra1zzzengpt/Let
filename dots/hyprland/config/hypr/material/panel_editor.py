"""Draft-only panel arrangement with explicit save and conflict detection."""
import copy
import json
import os
import subprocess
import settings_backend as backend

ZONES = ('modules-left', 'modules-center', 'modules-right')


def layout(data):
    return {zone: backend.module_list(data, zone) for zone in ZONES}


def move(draft, source, index, target, position):
    if source not in (*ZONES, 'hidden') or target not in (*ZONES, 'hidden'):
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
        raise ValueError('The panel changed elsewhere. Close and reopen the editor to reload it.')
    for zone in ZONES:
        names = draft[zone]
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError('Invalid module list')
        data[zone] = list(names)
    path = backend.bar_path()
    before = backend.backup(path)
    backend.atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
    try:
        result = subprocess.run(['pkill', '-USR2', '-u', str(os.getuid()), '-x', 'waybar'], capture_output=True, timeout=5)
        if result.returncode not in (0, 1):
            raise RuntimeError('Could not reload Waybar')
    except Exception:
        backend.atomic(path, before)
        raise


def open_editor(app):
    from gi.repository import Gtk, Gdk, GLib
    data = backend.read_bar()
    original = layout(data)
    draft = copy.deepcopy(original)
    enabled = [name for names in original.values() for name in names]
    pool = list(dict.fromkeys(name for zone in ZONES for name in backend.candidates(data, zone)))
    draft['hidden'] = [name for name in pool if name not in enabled]
    dialog = Gtk.Dialog(title='Arrange your panel', transient_for=app.window, modal=True)
    dialog.get_style_context().add_class('panel-editor')
    dialog.set_default_size(920, 680)
    dialog.add_button('Cancel', Gtk.ResponseType.CANCEL)
    save_button = dialog.add_button('Save', Gtk.ResponseType.OK)
    save_button.get_style_context().add_class('suggested-action')
    root = dialog.get_content_area()
    root.set_border_width(18)
    root.set_spacing(12)
    hint = Gtk.Label(label='Drag modules between Left, Center, Right and Hidden. Save applies the layout.', xalign=0, wrap=True)
    root.pack_start(hint, False, False, 0)
    preview = Gtk.Box(spacing=12, homogeneous=True)
    root.pack_start(preview, False, False, 0)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    root.pack_start(scroll, True, True, 0)
    columns = Gtk.Box(spacing=12, homogeneous=True)
    scroll.add(columns)
    status = Gtk.Label(xalign=0, wrap=True)
    root.pack_start(status, False, False, 0)
    targets = [Gtk.TargetEntry.new('application/x-let-panel-module', Gtk.TargetFlags.SAME_APP, 0)]
    alive = [True]
    dialog.connect('destroy', lambda *_: alive.__setitem__(0, False))

    def drop(widget, context, x, y, selection, info, stamp, zone, position):
        try:
            source, index = json.loads(selection.get_data().decode())
            move(draft, source, index, zone, position)
            Gtk.drag_finish(context, True, False, stamp)
            GLib.idle_add(render)
        except (ValueError, TypeError, IndexError, KeyError):
            Gtk.drag_finish(context, False, False, stamp)

    def destination(widget, zone, position):
        widget.drag_dest_set(Gtk.DestDefaults.ALL, targets, Gdk.DragAction.MOVE)
        widget.connect('drag-data-received', drop, zone, position)

    def shift(_, zone, index, direction):
        move(draft, zone, index, zone, index + (2 if direction > 0 else -1))
        render()

    def render():
        if not alive[0]:
            return False
        for container in (columns, preview):
            for child in container.get_children():
                child.destroy()
        for zone in ZONES:
            text = '  ·  '.join(backend.LABELS.get(name, name) for name in draft[zone]) or '—'
            label = Gtk.Label(label=text, wrap=True, xalign=0.5)
            label.set_max_width_chars(28)
            label.get_style_context().add_class('badge-pill')
            preview.pack_start(label, True, True, 0)
        for zone, title in [*[(zone, backend.SECTIONS[zone]) for zone in ZONES], ('hidden', 'Hidden')]:
            column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            columns.pack_start(column, True, True, 0)
            column.pack_start(Gtk.Label(label=title), False, False, 6)
            for index, name in enumerate(draft[zone]):
                row = Gtk.EventBox()
                row.get_style_context().add_class('panel-module')
                line = Gtk.Box(spacing=4)
                line.set_border_width(6)
                row.add(line)
                label = Gtk.Label(label='⠿  ' + backend.LABELS.get(name, name), xalign=0, wrap=True)
                label.set_max_width_chars(16)
                line.pack_start(label, True, True, 0)
                buttons = Gtk.Box(spacing=2)
                for direction, symbol in [(-1, '↑'), (1, '↓')]:
                    button = Gtk.Button(label=symbol)
                    button.get_style_context().add_class('panel-step')
                    button.set_sensitive(index > 0 if direction < 0 else index < len(draft[zone]) - 1)
                    button.connect('clicked', shift, zone, index, direction)
                    buttons.pack_start(button, False, False, 0)
                line.pack_end(buttons, False, False, 0)
                row.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.MOVE)
                row.connect('drag-data-get', lambda w, c, selection, i, t, z=zone, n=index: selection.set(selection.get_target(), 8, json.dumps([z, n]).encode()))
                destination(row, zone, index)
                column.pack_start(row, False, False, 0)
            end = Gtk.EventBox()
            label = Gtk.Label(label='Drop here', height_request=55)
            label.get_style_context().add_class('muted')
            end.add(label)
            destination(end, zone, len(draft[zone]))
            column.pack_start(end, True, True, 0)
        preview.show_all()
        columns.show_all()
        return False

    def response(_, code):
        if code != Gtk.ResponseType.OK:
            dialog.destroy()
            return
        dialog.set_sensitive(False)
        snapshot = copy.deepcopy(draft)
        def done(_):
            dialog.destroy()
            app.show_page('waybar')
        def failed(error):
            if alive[0]:
                dialog.set_sensitive(True)
                status.set_text(str(error))
        app.work(lambda: save(original, snapshot), 'Panel layout saved.', done=done, failed=failed)
    dialog.connect('response', response)
    render()
    dialog.show_all()
    return dialog
