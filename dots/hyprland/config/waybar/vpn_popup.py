"""A compact Mullvad control with a searchable, explicitly applied location picker."""
import math
import subprocess
import threading

import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Pango
import mullvad_status as vpn
import palettes


def presentation(data):
    state=data.get('state','unknown')
    details=data.get('details');details=details if isinstance(details,dict) else {}
    location=details.get('location') or {}
    country=str(location.get('country') or '')
    city=str(location.get('city') or '')
    states={
        'connected':('Connected',country or 'Mullvad VPN','Disconnect','disconnect'),
        'disconnected':('Internet blocked' if details.get('locked_down') else 'Not connected','Mullvad VPN','Connect','connect'),
        'connecting':('Connecting…',country or 'Mullvad VPN','Cancel connection','disconnect'),
        'disconnecting':('Disconnecting…','Mullvad VPN','Please wait',None),
        'error':('Connection failed','Mullvad VPN','Try again','connect'),
    }
    label,title,button,action=states.get(state,('Status unavailable','Mullvad VPN','Retry',None))
    return dict(state=state,status=label,title=title,detail=city if state=='connected' else
                'Choose a location below' if state=='disconnected' else '',button=button,action=action,country=country)


class VPNPanel:
    def __init__(self,box,window):
        self.window=window;self.alive=True;self.busy=False;self.acting=False;self.pending=None
        self.data={};self.selected=None;self.loaded=False;self.rows=[];self.last_error=False
        box.set_size_request(368,-1)
        hero=Gtk.Box(spacing=16);hero.get_style_context().add_class('vpn-hero')
        icon=Gtk.DrawingArea();icon.set_size_request(58,58);icon.connect('draw',self.draw_shield)
        self.icon=icon;hero.pack_start(icon,False,False,0)
        labels=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        self.state_label=Gtk.Label(label='Reading tunnel state…',xalign=0)
        self.state_label.get_style_context().add_class('eyebrow')
        self.title=Gtk.Label(label='Mullvad VPN',xalign=0);self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.get_style_context().add_class('vpn-country')
        self.detail=Gtk.Label(xalign=0);self.detail.get_style_context().add_class('muted')
        for label in (self.state_label,self.title,self.detail):labels.pack_start(label,False,False,0)
        hero.pack_start(labels,True,True,0);box.pack_start(hero,False,False,0)
        actions=Gtk.Box(spacing=8)
        self.main=Gtk.Button(label='Please wait');self.main.get_style_context().add_class('primary')
        self.main.connect('clicked',self.toggle);actions.pack_start(self.main,True,True,0)
        self.reconnect=Gtk.Button(label='↻');self.reconnect.set_tooltip_text('Reconnect')
        self.reconnect.connect('clicked',lambda *_:self.request('reconnect'))
        self.reconnect.set_no_show_all(True);actions.pack_start(self.reconnect,False,False,0)
        self.spinner=Gtk.Spinner();actions.pack_start(self.spinner,False,False,0)
        box.pack_start(actions,False,False,0)
        self.location=Gtk.Button(label='Change location  ▾')
        self.location.get_style_context().add_class('location-toggle')
        box.pack_start(self.location,False,False,0)
        self.picker=Gtk.Revealer();self.picker.set_transition_duration(160)
        self.picker.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.location.connect('clicked',lambda *_:self.picker.set_reveal_child(not self.picker.get_reveal_child()))
        box.pack_start(self.picker,False,False,0)
        inside=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);self.picker.add(inside)
        search=Gtk.SearchEntry();search.set_placeholder_text('Search countries…');self.search=search
        inside.pack_start(search,False,False,0)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(190);scroll.set_max_content_height(190)
        self.list=Gtk.ListBox();self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.get_style_context().add_class('country-list');scroll.add(self.list)
        self.list.set_filter_func(lambda row:search.get_text().casefold() in row.country[1].casefold() or search.get_text().casefold() in row.country[0])
        search.connect('search-changed',lambda *_:self.list.invalidate_filter())
        self.list.connect('row-selected',self.choose)
        inside.pack_start(scroll,False,False,0)
        self.apply=Gtk.Button(label='Select a country');self.apply.set_sensitive(False)
        self.apply.get_style_context().add_class('primary')
        self.apply.connect('clicked',lambda *_:self.request('country',self.selected[0]) if self.selected else None)
        inside.pack_start(self.apply,False,False,0)
        self.error=Gtk.Label(xalign=0,wrap=True);self.error.set_max_width_chars(42)
        self.error.get_style_context().add_class('muted');box.pack_start(self.error,False,False,0)
        self.main.set_sensitive(False)
        self.timer=GLib.timeout_add_seconds(3,self.poll)
        window.connect('destroy',self.close)
        self.request()

    def draw_shield(self,area,cr):
        _,_,raised,accent,_,muted=palettes.PALETTES[palettes.selected()]
        def color(value):cr.set_source_rgb(*(int(value[i:i+2],16)/255 for i in (1,3,5)))
        color(raised);cr.arc(29,29,28,0,math.tau);cr.fill()
        color(accent if self.data.get('state')=='connected' else muted)
        cr.set_line_width(2.5);cr.set_line_join(1);cr.set_line_cap(1)
        cr.move_to(29,12);cr.line_to(43,18);cr.line_to(41,32)
        cr.curve_to(40,39,34,43,29,46);cr.curve_to(24,43,18,39,17,32)
        cr.line_to(15,18);cr.close_path();cr.stroke()
        if self.data.get('state')=='connected':
            cr.move_to(23,28);cr.line_to(28,33);cr.line_to(36,24);cr.stroke()
        else:
            cr.arc(29,29,3,0,math.tau);cr.fill()
        return False

    def choose(self,_,row):
        self.selected=row.country if row else None
        self.update_controls()

    def update_controls(self):
        view=presentation(self.data)
        self.main.set_label('Retry' if self.last_error else view['button'])
        self.main.set_sensitive(not self.acting and (self.last_error or view['action'] is not None or view['state']=='unknown'))
        self.reconnect.set_visible(view['state']=='connected')
        self.reconnect.set_sensitive(not self.acting and not self.last_error)
        self.apply.set_label('Connect to '+self.selected[1] if self.selected else 'Select a country')
        self.apply.set_sensitive(self.selected is not None and not self.acting)
        self.location.set_sensitive(self.loaded and not self.acting)
        if self.acting or view['state'] in ('connecting','disconnecting'):self.spinner.start()
        else:self.spinner.stop()

    def toggle(self,*_):
        self.request(None if self.last_error else presentation(self.data)['action'])

    def poll(self):
        self.request();return self.alive

    def request(self,action=None,country=None):
        if not self.alive:return
        if self.busy:
            if action:
                self.pending=(action,country);self.acting=True;self.update_controls()
            return
        self.busy=True;self.acting=bool(action);self.update_controls()
        need_rows=not self.loaded
        def worker():
            data=None;rows=None;error=''
            try:
                if action:vpn.action(action,country)
                data=vpn.status()
                if need_rows:rows=vpn.countries()
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:error=str(exc)
            GLib.idle_add(self.received,data,rows,error)
        threading.Thread(target=worker,daemon=True).start()

    def received(self,data,rows,error):
        if not self.alive:return False
        self.busy=False;self.acting=False;self.last_error=data is None
        if data is not None:
            self.data=data;view=presentation(data)
            self.state_label.set_text(view['status']);self.title.set_text(view['title']);self.detail.set_text(view['detail'])
        else:self.state_label.set_text('Status unavailable')
        if rows is not None:
            self.loaded=True
            for code,name in rows:
                row=Gtk.ListBoxRow();row.country=(code,name)
                label=Gtk.Label(label=name,xalign=0);label.set_margin_start(12);label.set_margin_end(12)
                label.set_margin_top(9);label.set_margin_bottom(9);row.add(label)
                self.list.add(row);self.rows.append(row)
            self.list.show_all()
            current=presentation(self.data)['country']
            row=next((r for r in self.rows if r.country[1]==current),None)
            if row:self.list.select_row(row)
        self.error.set_text(error);self.icon.queue_draw();self.update_controls()
        if self.pending:
            action,country=self.pending;self.pending=None;self.request(action,country)
        return False

    def close(self,*_):
        self.alive=False;self.pending=None
        if self.timer:GLib.source_remove(self.timer);self.timer=None
