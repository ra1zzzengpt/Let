#!/usr/bin/env python3
"""Keyboard-driven layer-shell wallpaper carousel, with no taskbar window."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('GtkLayerShell', '0.1')
gi.require_foreign('cairo')
from gi.repository import Gtk, Gdk, Gio, GLib, GdkPixbuf, Pango, GtkLayerShell as Layer
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "waybar"))
import popup_position
import typing_sound
from material_surface import draw_surface
from wallpaper_library import (EFFECTS, SHUFFLE, TRANSITIONS, apply_image, discover, read_settings,
                               refresh_effect, rotate_image, transform, update_preferences)

CSS = b"""
* { font-family: "Google Sans", "Noto Sans", sans-serif; color: #e6e6e6; }
window { background: #1c1c1c; border: 1px solid #444; border-radius: 28px; }
button, entry, combobox button { background-image: none; background: #303030; border: none; border-radius: 16px; padding: 8px 12px; transition: background-color 180ms ease; }
button:hover { background: #464646; }
button:checked { background: #555; }
.primary { background: #ddd; }
.primary label { color: #161616; font-weight: bold; }
.primary:hover { background: #fff; }
.title { font-size: 18px; font-weight: bold; }
.muted { color: #aaa; font-size: 11px; }
.card { background: #262626; border-radius: 20px; padding: 8px; }
.current { background: #484848; }
"""

class Picker(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='local.homelet.Wallpapers', flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.window = None
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.generation = 0
        self.busy = False
        self.connect('activate', self.activate_window)
        self.connect('shutdown', lambda *_: self.pool.shutdown(wait=False, cancel_futures=True))

    def activate_window(self, *_):
        monitor = popup_position.resolve_monitor(popup_position.capture())
        if popup_position.toggle_here(self.window, monitor):
            self.window.destroy(); return
        if self.window:
            self.window.destroy()
        self.settings = read_settings(); self.selected = None; self.paths = []; self.index = 0
        self.rotations = self.settings.get('rotations', {}).copy()
        win = Gtk.ApplicationWindow(application=self, title='Let wallpaper widget')
        self.window = win
        win.set_decorated(False); win.set_resizable(False)
        visual = win.get_screen().get_rgba_visual()
        if visual: win.set_visual(visual)
        win.set_app_paintable(True); win.connect('draw', self.draw_surface)
        Layer.init_for_window(win); Layer.set_namespace(win, 'homelet-wallpaper-picker')
        popup_position.bind_monitor(win, monitor)
        Layer.set_layer(win, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
        Layer.set_anchor(win, Layer.Edge.BOTTOM, True); Layer.set_margin(win, Layer.Edge.BOTTOM, 12)
        for edge in (Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(win, edge, True); Layer.set_margin(win, edge, 12)
        win.connect('destroy', self.closed); win.connect('key-press-event', self.key)
        typing_sound.attach_window(win)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); outer.set_border_width(18); win.add(outer)
        header = Gtk.Box(spacing=10); outer.pack_start(header,False,False,0)
        title = Gtk.Label(label='Wallpapers',xalign=0); title.get_style_context().add_class('title'); header.pack_start(title,True,True,0)
        self.favorite_filter = Gtk.ToggleButton(label='Favorites'); self.favorite_filter.connect('toggled',lambda *_: self.filter()); header.pack_start(self.favorite_filter,False,False,0)
        self.add = Gtk.Button(label='Folder +')
        self.add.connect('clicked', self.add_folder)
        header.pack_start(self.add, False, False, 0)
        for label, callback in [('Refresh',lambda *_: self.populate()),('×',lambda *_: win.destroy())]:
            b = Gtk.Button(label=label); b.connect('clicked',callback); header.pack_start(b,False,False,0)
        filters = Gtk.Box(spacing=10); outer.pack_start(filters,False,False,0)
        self.search = Gtk.SearchEntry(placeholder_text='Search wallpapers…'); self.search.connect('search-changed',lambda *_: self.filter()); filters.pack_start(self.search,True,True,0)
        self.folders = Gtk.ComboBoxText(); self.folders.connect('changed',lambda *_: self.filter()); filters.pack_start(self.folders,False,False,0)
        effects = Gtk.Box(spacing=10); outer.pack_start(effects,False,False,0)
        effects.pack_start(Gtk.Label(label='Wallpaper colors'),False,False,0)
        self.effect = Gtk.ComboBoxText()
        for key,label in EFFECTS.items():self.effect.append(key,label)
        self.effect.set_active_id(self.settings['effect'])
        self.effect_handler=self.effect.connect('changed',self.change_effect);effects.pack_start(self.effect,True,True,0)
        options = Gtk.Box(spacing=10)
        outer.pack_start(options, False, False, 0)
        self.options = {}
        for key, label, choices, default in [('shuffle', 'Shuffle', SHUFFLE, 'off'),
                                             ('transition', 'Transition', TRANSITIONS, 'random')]:
            options.pack_start(Gtk.Label(label=label), False, False, 0)
            combo = Gtk.ComboBoxText()
            for value, title in choices.items():
                combo.append(value, title)
            combo.set_active_id(self.settings.get(key, default))
            handler = combo.connect('changed', self.change_option, key)
            self.options[key] = (combo, handler, default)
            options.pack_start(combo, True, True, 0)
        self.options['shuffle'][0].set_tooltip_text(
            'Choose from all added folders, even when the picker is closed. Paused for video wallpapers.')
        self.card_count = 3
        self.row = Gtk.Box(spacing=10, homogeneous=True)
        outer.pack_start(self.row, False, False, 0)
        self.row.connect('size-allocate', self.resize_cards)
        self.cards = []
        controls = Gtk.Box(spacing=10); outer.pack_start(controls,False,False,0)
        for label,step in [('‹',-1),('›',1)]:
            b = Gtk.Button(label=label); b.connect('clicked',lambda _,d=step:self.move(d)); controls.pack_start(b,False,False,0)
        self.count = Gtk.Label(); controls.pack_start(self.count,True,True,0)
        self.rotate_buttons = []
        for label, direction, delta in [('↶ 90°', 'left', -90), ('↷ 90°', 'right', 90)]:
            button = Gtk.Button(label=label)
            button.set_tooltip_text(f'Rotate {direction} (Ctrl + {direction.title()})')
            button.connect('clicked', lambda _, d=delta: self.rotate(d))
            controls.pack_start(button, False, False, 0)
            self.rotate_buttons.append(button)
        self.favorite = Gtk.Button(label='☆'); self.favorite.connect('clicked',self.toggle_favorite); controls.pack_start(self.favorite,False,False,0)
        self.apply = Gtk.Button(label='Apply ↵'); self.apply.get_style_context().add_class('primary'); self.apply.connect('clicked',self.apply_selected); controls.pack_start(self.apply,False,False,0)
        self.status = Gtk.Label(label='← → browse · Ctrl + ← → rotate · Enter apply · Esc close',xalign=0); self.status.get_style_context().add_class('muted'); self.status.set_max_width_chars(70); self.status.set_ellipsize(Pango.EllipsizeMode.END); outer.pack_start(self.status,False,False,0)
        self.populate(); win.show_all(); win.present()

    draw_surface = staticmethod(draw_surface)

    def key(self,win,event):
        if event.keyval == Gdk.KEY_Escape: win.destroy(); return True
        if event.keyval in (Gdk.KEY_Left,Gdk.KEY_Right):
            step = -1 if event.keyval == Gdk.KEY_Left else 1
            if event.state & Gdk.ModifierType.CONTROL_MASK: self.rotate(step * 90)
            else: self.move(step)
            return True
        if event.keyval in (Gdk.KEY_Return,Gdk.KEY_KP_Enter): self.apply_selected(); return True
        return False

    def closed(self,*_):
        self.generation += 1; self.window = None

    def populate(self):
        self.settings = read_settings(); self.all_paths = discover(self.settings)
        self.folders.remove_all(); self.folders.append('*','All folders')
        for folder in self.settings['folders']: self.folders.append(str(Path(folder).resolve()),Path(folder).name)
        self.folders.set_active(0); self.filter()

    def filter(self):
        if not hasattr(self,'all_paths'): return
        selected = str(self.selected or self.settings['selected'])
        folder = self.folders.get_active_id(); query = self.search.get_text().casefold()
        self.paths = [p for p in self.all_paths if query in p.name.casefold()
                      and (not folder or folder == '*' or str(p.parent) == folder)
                      and (not self.favorite_filter.get_active() or str(p) in self.settings['favorites'])]
        self.index = next((i for i,p in enumerate(self.paths) if str(p) == selected),0)
        self.render()

    def move(self,step):
        if self.paths: self.index = (self.index + step) % len(self.paths); self.render()

    def rotate(self, delta):
        if self.selected is None or self.busy: return
        path = str(self.selected)
        self.rotations[path] = (self.rotations.get(path, 0) + delta) % 360
        if self.selected_preview:
            self.show_preview(*self.selected_preview, self.rotations[path])
        self.status.set_text('Press Apply to save this rotation.')

    def update_controls(self):
        for button in (self.apply, *self.rotate_buttons):
            button.set_sensitive(self.selected is not None and not self.busy)
        self.effect.set_sensitive(not self.busy)
        self.add.set_sensitive(not self.busy)
        self.favorite.set_sensitive(bool(self.paths) and not self.busy)
        for combo, _, _ in self.options.values():
            combo.set_sensitive(not self.busy)

    def render(self):
        self.generation += 1; generation = self.generation
        self.selected = self.paths[self.index] if self.paths else None
        self.selected_preview = None
        self.count.set_text(f'{self.index+1} / {len(self.paths)}' if self.paths else 'No matches')
        self.update_controls()
        self.favorite.set_label('★' if str(self.selected) in self.settings['favorites'] else '☆')
        for child in self.row.get_children():
            child.destroy()
        self.cards = []
        count = min(self.card_count, len(self.paths))
        start = max(0, min(self.index - count // 2, len(self.paths) - count))
        for index in range(start, start + count):
            path = self.paths[index]
            card = Gtk.Button()
            card.get_style_context().add_class('card')
            if index == self.index:
                card.get_style_context().add_class('current')
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.add(box)
            im = Gtk.Image()
            im.set_size_request(150, 140)
            box.pack_start(im, False, False, 0)
            name = Gtk.Label(label=path.stem)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            name.set_max_width_chars(18)
            box.pack_start(name, False, False, 0)
            card.set_tooltip_text(str(path))
            card.connect('clicked', lambda _, i=index: self.select_card(i))
            self.row.pack_start(card, True, True, 0)
            self.cards.append((card, im, name))
            future = self.pool.submit(self.thumbnail, path, self.effect.get_active_id())
            future.add_done_callback(lambda f, img=im, p=path: GLib.idle_add(self.thumbnail_ready, f, img, p, generation))
        self.row.show_all()

    def select_card(self, index):
        if index == self.index:
            self.apply_selected()
        else:
            self.index = index
            self.render()

    def resize_cards(self, _, allocation):
        count = max(1, allocation.width // 200)
        if count != self.card_count:
            self.card_count = count
            GLib.idle_add(self.render_if_open)

    def render_if_open(self):
        if self.window:
            self.render()
        return False

    @staticmethod
    def thumbnail(path, effect):
        source = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 180, 180, True).apply_embedded_orientation()
        return transform(source, effect)

    @staticmethod
    def show_preview(image, source, rotation):
        # Fit the 180 × 140 card after both EXIF orientation and the user's turn.
        preview = rotate_image(source, rotation)
        if preview.get_height() > 140:
            width = max(1, round(140 * preview.get_width() / preview.get_height()))
            preview = preview.scale_simple(width, 140, GdkPixbuf.InterpType.BILINEAR)
        image.set_from_pixbuf(preview)

    def thumbnail_ready(self, future, image, path, generation):
        if self.window and generation == self.generation:
            try:
                source = future.result()
                if path == self.selected:
                    # Turn the small preview immediately, without reloading the gallery.
                    self.selected_preview = (image, source)
                self.show_preview(image, source, self.rotations.get(str(path), 0))
            except Exception:
                image.set_from_icon_name('image-missing', Gtk.IconSize.DIALOG)
        return False

    def change_option(self, combo, key):
        value = combo.get_active_id()
        message = 'Transition saved.'
        if key == 'shuffle':
            if value == 'off':
                message = 'Shuffle off. Your current wallpaper will stay in place.'
            elif self.settings.get('video'):
                message = 'Shuffle saved. Stop the video wallpaper to resume.'
            elif value == 'startup':
                message = 'A random wallpaper will be chosen at each desktop startup.'
            else:
                message = f'Shuffle: {SHUFFLE[value].lower()} · All folders'
        self.save_preferences(message, **{key: value})

    def save_preferences(self, message, **changes):
        self.busy = True
        self.update_controls()
        self.hold()  # Finish the write even if Esc closes the picker immediately.
        future = self.pool.submit(update_preferences, **changes)
        future.add_done_callback(lambda f: GLib.idle_add(self.preferences_saved, f, changes, message))

    def preferences_saved(self, future, changes, message):
        self.busy = False
        self.release()
        if not self.window: return False
        try:
            self.settings = future.result()
            self.status.set_text(message)
            if 'folders' in changes: self.populate()
            if 'favorites' in changes: self.filter()
        except Exception as error:
            self.status.set_text(f'Could not save: {error}')
        for key, (combo, handler, default) in self.options.items():
            with combo.handler_block(handler):
                combo.set_active_id(self.settings.get(key, default))
        self.update_controls()
        return False

    def toggle_favorite(self,*_):
        if self.selected is None: return
        favorites = self.settings['favorites'].copy()
        value = str(self.selected)
        if value in favorites: favorites.remove(value)
        else: favorites.append(value)
        self.save_preferences('Favorites updated.', favorites=favorites)

    def add_folder(self,*_):
        dialog = Gtk.FileChooserDialog(title='Wallpaper folder',transient_for=self.window,action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Add folder',Gtk.ResponseType.OK)
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.NONE)
        if dialog.run() == Gtk.ResponseType.OK:
            folder = dialog.get_filename()
            if folder not in self.settings['folders']:
                self.save_preferences('Folder added.', folders=[*self.settings['folders'], folder])
        dialog.destroy()
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.EXCLUSIVE)

    def change_effect(self,*_):
        if self.busy:return
        self.busy = True
        self.status.set_text('Updating wallpaper colors…')
        self.render()
        future=self.pool.submit(refresh_effect,self.effect.get_active_id())
        future.add_done_callback(lambda f:GLib.idle_add(self.applied,f))

    def apply_selected(self,*_):
        if self.selected is None or self.busy: return
        self.busy = True
        self.update_controls()
        self.status.set_text('Applying wallpaper…')
        future = self.pool.submit(apply_image, self.selected, self.effect.get_active_id(),
                                  self.rotations.get(str(self.selected), 0))
        future.add_done_callback(lambda f: GLib.idle_add(self.applied,f))

    def applied(self,future):
        self.busy = False
        if not self.window: return False
        try:
            future.result()
            self.settings = read_settings()
            self.status.set_text('Wallpaper applied.')
        except Exception as error:
            self.status.set_text(f'Could not apply: {error}')
            self.effect.handler_block(self.effect_handler)
            self.effect.set_active_id(read_settings()['effect'])
            self.effect.handler_unblock(self.effect_handler)
            self.render()
        self.update_controls()
        return False

if __name__ == '__main__':
    provider = Gtk.CssProvider(); provider.load_from_data(CSS + b'\n' + (Path(__file__).resolve().parents[2]/'waybar/colors.css').read_bytes())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    raise SystemExit(Picker().run(sys.argv))
