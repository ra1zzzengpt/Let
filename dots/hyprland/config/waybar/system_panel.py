"""Right-hand system drawer: clock, notification controls and Mako history."""
import datetime as dt
import subprocess
import threading
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Pango
import notification_history as history
from quick_settings import QuickSettings


class SystemPanel:
    def __init__(self,box,window,backlight):
        self.alive=True;self.busy=False;self.pending=None;self.last=None
        clock=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        self.time=Gtk.Label(xalign=0);self.time.get_style_context().add_class('drawer-clock')
        self.date=Gtk.Label(xalign=0);self.date.get_style_context().add_class('muted')
        clock.pack_start(self.time,False,False,0);clock.pack_start(self.date,False,False,0)
        box.pack_start(clock,False,False,8)
        scroll=Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(90)
        box.pack_start(scroll,True,True,0)
        body=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        scroll.add(body)
        self.quick=QuickSettings(body,window.get_application(),backlight)
        self.dnd=self.quick.dnd
        self.dnd.connect('clicked',lambda *_:self.request('dnd'))
        header=Gtk.Box(spacing=8)
        title=Gtk.Label(label='Notifications',xalign=0);title.get_style_context().add_class('section')
        header.pack_start(title,False,False,0)
        self.count=Gtk.Label(label='');self.count.get_style_context().add_class('muted')
        header.pack_start(self.count,False,False,0)
        self.clear=Gtk.Button(label='Dismiss active');self.clear.set_sensitive(False)
        self.clear.get_style_context().add_class('notification-action')
        self.clear.connect('clicked',lambda *_:self.request('dismiss_all'))
        header.pack_end(self.clear,False,False,0);body.pack_start(header,False,False,0)
        self.items=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        body.pack_start(self.items,False,False,0)
        self.error=Gtk.Label(xalign=0,wrap=True);self.error.set_max_width_chars(40)
        self.error.get_style_context().add_class('muted');box.pack_start(self.error,False,False,0)
        self.timer=GLib.timeout_add_seconds(5,self.tick);window.connect('destroy',self.close)
        self.tick()

    def tick(self):
        now=dt.datetime.now();self.time.set_text(now.strftime('%H:%M'));self.date.set_text(now.strftime('%A, %d %B'))
        self.quick.poll()
        self.request();return self.alive

    def request(self,action=None,ident=None):
        if not self.alive:return
        if self.busy:
            if action:self.pending=(action,ident)
            return
        self.busy=True
        if action:self.dnd.set_sensitive(False);self.clear.set_sensitive(False)
        def worker():
            error='';data=None
            try:
                if action:history.action(action,ident)
                data=history.snapshot()
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
                error='Notifications unavailable. Check that Mako is running.'
            GLib.idle_add(self.received,data,error)
        threading.Thread(target=worker,daemon=True).start()

    def received(self,data,error):
        if not self.alive:return False
        self.busy=False;self.error.set_text(error)
        paused=bool(data and data['paused'])
        self.dnd.update(paused, ('On' if paused else 'Off') if data else 'Unavailable', data is not None)
        self.clear.set_sensitive(data is not None and data['active_count']>0)
        if data is not None:
            self.count.set_text(str(len(data['rows'])))
            if data['rows']!=self.last:self.render(data['rows']);self.last=data['rows']
        if self.pending:
            action,ident=self.pending;self.pending=None;self.request(action,ident)
        return False

    def render(self,rows):
        for child in self.items.get_children():child.destroy()
        if not rows:
            empty=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8)
            empty.set_margin_top(32);empty.set_margin_bottom(32)
            icon=Gtk.Label(label='✓');icon.get_style_context().add_class('empty-notifications')
            empty.pack_start(icon,False,False,0)
            empty.pack_start(Gtk.Label(label='All caught up'),False,False,0)
            caption=Gtk.Label(label='Your recent notifications will appear here.');caption.set_line_wrap(True)
            caption.get_style_context().add_class('muted');empty.pack_start(caption,False,False,0)
            self.items.pack_start(empty,False,False,0)
        for row in rows:
            card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
            card.get_style_context().add_class('notification-card')
            header=Gtk.Box(spacing=8)
            app=Gtk.Label(label=row['app'],xalign=0);app.set_ellipsize(Pango.EllipsizeMode.END)
            app.get_style_context().add_class('eyebrow');header.pack_start(app,True,True,0)
            badge=Gtk.Label(label='Active' if row['active'] else 'Recent');badge.get_style_context().add_class('muted')
            header.pack_end(badge,False,False,0);card.pack_start(header,False,False,0)
            title=Gtk.Label(label=row['summary'],xalign=0,wrap=True)
            title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);title.set_max_width_chars(34)
            title.get_style_context().add_class('notification-title');card.pack_start(title,False,False,0)
            if row['body']:
                body=Gtk.Label(label=row['body'],xalign=0,wrap=True)
                body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);body.set_max_width_chars(34)
                body.set_lines(4);body.set_ellipsize(Pango.EllipsizeMode.END)
                body.get_style_context().add_class('muted');card.pack_start(body,False,False,0)
            if row['active']:
                actions=Gtk.Box(spacing=6)
                for label,action in ([('Open','open')] if row['open'] else [])+[('Dismiss','dismiss')]:
                    button=Gtk.Button(label=label);button.get_style_context().add_class('notification-action')
                    button.connect('clicked',lambda _,a=action,i=row['id']:self.request(a,i))
                    actions.pack_end(button,False,False,0)
                card.pack_start(actions,False,False,0)
            self.items.pack_start(card,False,False,0)
        self.items.show_all()

    def close(self,*_):
        self.quick.close()
        self.alive=False;self.pending=None
        if self.timer:GLib.source_remove(self.timer);self.timer=None
