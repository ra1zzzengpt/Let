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
from wallpaper_library import read_settings, save_settings, discover, apply_image, refresh_effect, transform, EFFECTS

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
        for label, callback in [('Folder +',self.add_folder),('Refresh',lambda *_: self.populate()),('×',lambda *_: win.destroy())]:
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
        self.card_count = 3
        self.row = Gtk.Box(spacing=10, homogeneous=True)
        outer.pack_start(self.row, False, False, 0)
        self.row.connect('size-allocate', self.resize_cards)
        self.cards = []
        controls = Gtk.Box(spacing=10); outer.pack_start(controls,False,False,0)
        for label,step in [('‹',-1),('›',1)]:
            b = Gtk.Button(label=label); b.connect('clicked',lambda _,d=step:self.move(d)); controls.pack_start(b,False,False,0)
        self.count = Gtk.Label(); controls.pack_start(self.count,True,True,0)
        self.favorite = Gtk.Button(label='☆'); self.favorite.connect('clicked',self.toggle_favorite); controls.pack_start(self.favorite,False,False,0)
        self.apply = Gtk.Button(label='Apply ↵'); self.apply.get_style_context().add_class('primary'); self.apply.connect('clicked',self.apply_selected); controls.pack_start(self.apply,False,False,0)
        self.status = Gtk.Label(label='← → browse · Enter apply · Esc close',xalign=0); self.status.get_style_context().add_class('muted'); self.status.set_max_width_chars(70); self.status.set_ellipsize(Pango.EllipsizeMode.END); outer.pack_start(self.status,False,False,0)
        self.populate(); win.show_all(); win.present()

    draw_surface = staticmethod(draw_surface)

    def key(self,win,event):
        if event.keyval == Gdk.KEY_Escape: win.destroy(); return True
        if event.keyval in (Gdk.KEY_Left,Gdk.KEY_Right):
            self.move(-1 if event.keyval == Gdk.KEY_Left else 1); return True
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

    def render(self):
        self.generation += 1; generation = self.generation
        self.selected = self.paths[self.index] if self.paths else None
        self.count.set_text(f'{self.index+1} / {len(self.paths)}' if self.paths else 'No matches')
        self.apply.set_sensitive(bool(self.paths) and not self.busy); self.favorite.set_sensitive(bool(self.paths))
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
            future = self.pool.submit(self.thumbnail, path, 180, 140, self.effect.get_active_id())
            future.add_done_callback(lambda f, img=im, g=generation: GLib.idle_add(self.thumbnail_ready, f, img, g))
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
    def thumbnail(path,w,h,effect):
        source=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path),w,h,True).apply_embedded_orientation()
        return transform(source,effect)

    def thumbnail_ready(self,future,image,generation):
        if self.window and generation == self.generation:
            try: image.set_from_pixbuf(future.result())
            except Exception: image.set_from_icon_name('image-missing',Gtk.IconSize.DIALOG)
        return False

    def toggle_favorite(self,*_):
        if self.selected is None: return
        data = read_settings(); value = str(self.selected)
        if value in data['favorites']: data['favorites'].remove(value)
        else: data['favorites'].append(value)
        save_settings(data); self.settings = data; self.filter()

    def add_folder(self,*_):
        dialog = Gtk.FileChooserDialog(title='Wallpaper folder',transient_for=self.window,action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Add folder',Gtk.ResponseType.OK)
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.NONE)
        if dialog.run() == Gtk.ResponseType.OK:
            folder = dialog.get_filename(); data = read_settings()
            if folder not in data['folders']: data['folders'].append(folder)
            save_settings(data); self.populate()
        dialog.destroy()
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.EXCLUSIVE)

    def change_effect(self,*_):
        if self.busy:return
        self.busy=True;self.apply.set_sensitive(False);self.effect.set_sensitive(False)
        self.status.set_text('Updating wallpaper colors…')
        self.render()
        future=self.pool.submit(refresh_effect,self.effect.get_active_id())
        future.add_done_callback(lambda f:GLib.idle_add(self.applied,f))

    def apply_selected(self,*_):
        if self.selected is None or self.busy: return
        self.busy = True
        self.apply.set_sensitive(False); self.effect.set_sensitive(False); self.status.set_text('Applying wallpaper…')
        future = self.pool.submit(apply_image,self.selected,self.effect.get_active_id())
        future.add_done_callback(lambda f: GLib.idle_add(self.applied,f))

    def applied(self,future):
        self.busy = False
        if not self.window: return False
        try: future.result(); self.status.set_text('Wallpaper applied. Your choice is saved for the next login.')
        except Exception as error:
            self.status.set_text(f'Could not apply: {error}')
            self.effect.handler_block(self.effect_handler)
            self.effect.set_active_id(read_settings()['effect'])
            self.effect.handler_unblock(self.effect_handler)
            self.render()
        self.effect.set_sensitive(True)
        self.apply.set_sensitive(self.selected is not None)
        return False

if __name__ == '__main__':
    provider = Gtk.CssProvider(); provider.load_from_data(CSS + b'\n' + (Path(__file__).resolve().parents[2]/'waybar/colors.css').read_bytes())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    raise SystemExit(Picker().run(sys.argv))
