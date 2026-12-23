"""Per-device motion profiles and global Hyprland mouse shortcuts."""
import json
import re
import subprocess

from gi.repository import Gtk
from headset_view import DeviceStage
import keybinds
import system_settings as system


BUTTONS = {'mouse:275': 'Back', 'mouse:276': 'Forward', 'mouse:274': 'Middle',
           'mouse_up': 'Scroll up', 'mouse_down': 'Scroll down'}
# Material IDs of the two thumb paddles and the wheel in r5.frag.
FEATURES = {'mouse:275': 6, 'mouse:276': 7, 'mouse:274': 5, 'mouse_up': 5, 'mouse_down': 5}


def is_r5(name):
    return bool(re.search(r'attack-shark-r5-ultra(?:-|$)', name))


def pointers(devices):
    names = [entry.get('name', '') for entry in devices.get('mice', [])]
    return sorted(dict.fromkeys(name for name in names if system.MOUSE_NAME.fullmatch(name)
                  and not re.search('consumer-control|touchpad|trackpad|virtual-device|keychron|keyboard', name)),
                  key=lambda name: not is_r5(name))


def page(app):
    app.heading('Mouse', 'Tune an individual pointer and assign desktop shortcuts.')
    try:
        raw = subprocess.run(['hyprctl', '-j', 'devices'], capture_output=True, timeout=3, check=True)
        names = pointers(json.loads(raw.stdout))
    except (OSError, ValueError, subprocess.SubprocessError):
        names = []
    profiles = system.read().get('mice', {})
    selected = getattr(app, 'selected_mouse', None)
    if selected not in names:
        selected = names[0] if names else None
    if selected:
        profile_card(app, names, selected, profiles.get(selected))
    else:
        card = app.blob()
        card.pack_start(app.setting_row('No mouse detected', 'Connect a mouse and refresh.', 'mouse', (
            app.button('Refresh', lambda _: app.show_page('mouse'), 'pill-btn'),)), False, False, 0)
        app.content.pack_start(card, False, False, 0)
    shortcuts(app)


def profile_card(app, names, selected, saved):
    card, body = app.card(pad=18, spacing=14)
    app.content.pack_start(card, False, False, 0)
    header = Gtk.Box(spacing=8)
    body.pack_start(header, False, False, 0)
    r5 = is_r5(selected)
    header.pack_start(app.label('ATTACK SHARK' if r5 else 'Pointer', 'row-title'), True, True, 0)
    if len(names) > 1:
        devices = Gtk.ComboBoxText()
        for name in names:
            devices.append(name, name.replace('-', ' ').title())
        devices.set_active_id(selected)
        def change(combo):
            app.selected_mouse = combo.get_active_id()
            app.show_page('mouse')
        devices.connect('changed', change)
        header.pack_end(devices, False, False, 0)
    else:
        badge = app.label('Connected', 'badge-pill')
        badge.set_tooltip_text(selected)
        header.pack_end(badge, False, False, 0)
    hero = Gtk.Box(spacing=22)
    body.pack_start(hero, False, False, 0)
    stage = None
    if r5:
        stage = DeviceStage('r5', 'Attack Shark R5 Ultra', (-2.36, .63, 1.01), 'input-mouse-symbolic', 264)
        hero.pack_start(stage, False, False, 0)
    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, valign=Gtk.Align.CENTER)
    hero.pack_start(panel, True, True, 0)
    panel.pack_start(app.label('R5 Ultra' if r5 else selected.replace('-', ' ').title(), 'page-title'), False, False, 0)
    if r5:
        panel.pack_start(app.label('PAW3950 MAX   ·   39 g   ·   61 × 119.5 mm', 'row-desc'), False, False, 0)
    values = saved or system.mouse_profile({})
    fields = {}
    for key, title, low, high, step in (('speed', 'Sensitivity', -100, 100, 1), ('scroll', 'Scroll speed', 10, 300, 5)):
        line = Gtk.Box(spacing=8)
        line.pack_start(app.label(title, 'row-title'), True, True, 0)
        value = app.label('', 'badge-pill')
        line.pack_end(value, False, False, 0)
        panel.pack_start(line, False, False, 0)
        slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, step)
        slider.set_draw_value(False)
        slider.get_accessible().set_name(title)
        slider.set_value(values[key])
        def update(scale, label=value, speed=key == 'speed'):
            v = scale.get_value() / 100
            label.set_text(f'{v:+.2f}' if speed else f'{v:.2f}×')
        update(slider)
        slider.connect('value-changed', update)
        panel.pack_start(slider, False, False, 0)
        fields[key] = slider.get_value
    if stage:
        buttons = Gtk.Box(spacing=8, homogeneous=True)
        body.pack_start(buttons, False, False, 0)
        for key in ('mouse:275', 'mouse:276', 'mouse:274'):
            btn = app.button(BUTTONS[key] + '  +', lambda _, k=key: assign(app, k), 'pill-btn')
            btn.set_tooltip_text('Add shortcut · ' + BUTTONS[key])
            btn.connect('enter-notify-event', lambda *_, feature=FEATURES[key]: stage.view.highlight(feature))
            btn.connect('leave-notify-event', lambda *_: stage.view.highlight(0))
            buttons.pack_start(btn, True, True, 0)
    body.pack_start(app.divider(), False, False, 0)
    for key, title, desc in (('acceleration', 'Pointer acceleration', 'Adaptive speed when enabled, flat response when off.'),
                             ('natural', 'Natural scrolling', 'Reverse the direction of the wheel.'),
                             ('left', 'Left-handed mode', 'Swap the primary and secondary buttons.')):
        switch = app.switch(values[key])
        switch.get_accessible().set_name(title)
        line = Gtk.Box(spacing=10)
        line.pack_start(app.label(title, 'row-title'), True, True, 0)
        line.set_tooltip_text(desc)
        line.pack_end(switch, False, False, 0)
        body.pack_start(line, False, False, 0)
        fields[key] = switch.get_active
    def save(_, reset=False):
        profile = None if reset else {key: read() for key, read in fields.items()}
        app.work(lambda: system.update_mouse(selected, profile), 'Mouse profile reset.' if reset else 'Mouse profile applied.')
    footer = Gtk.Box(spacing=8)
    footer.pack_start(app.label('Hyprland only · hardware DPI stays unchanged.', 'row-desc'), True, True, 0)
    reset = app.button('Reset', lambda b: save(b, True), 'pill-btn')
    reset.set_sensitive(saved is not None)
    footer.pack_start(reset, False, False, 0)
    footer.pack_start(app.button('Apply', save, 'primary-btn'), False, False, 0)
    body.pack_start(footer, False, False, 0)


def assign(app, key):
    app.open_keybind_dialog(buttons=BUTTONS, initial={'key': key, 'mods': ['SUPER']})


def shortcuts(app):
    card = app.blob()
    app.content.pack_start(card, False, False, 0)
    add = app.button('Add shortcut', lambda _: assign(app, 'mouse:275'), 'pill-btn')
    card.pack_start(app.setting_row('Button shortcuts', 'Side buttons, middle click and wheel · all mice',
                                    'keybinds', (add,)), False, False, 0)
    for bind in keybinds.load():
        if bind['key'] not in BUTTONS:
            continue
        title = ' + '.join([*bind['mods'], BUTTONS[bind['key']]])
        controls = (app.button('Edit', lambda _, b=bind: app.open_keybind_dialog(b, buttons=BUTTONS), 'pill-btn'),
                    app.button('Delete', lambda _, i=bind['id']: app.work(lambda: keybinds.remove(i), 'Shortcut removed.'), 'pill-btn'))
        card.pack_start(app.divider(), False, False, 0)
        desc = 'Disabled' if bind['disabled'] else bind['description'] or bind['command'] or bind['action']
        card.pack_start(app.setting_row(title, desc, None, controls), False, False, 0)
