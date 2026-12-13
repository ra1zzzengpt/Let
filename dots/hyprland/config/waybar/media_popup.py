"""An event-driven MPRIS panel; connections and timer live only while open."""
import gi
gi.require_version('Playerctl', '2.0')
from gi.repository import Gtk, GLib, Playerctl


def add_media(box):
    box.set_size_request(390, -1)
    manager = Playerctl.PlayerManager()
    selector = Gtk.ComboBoxText()
    title = Gtk.Label(xalign=0, wrap=True)
    title.set_max_width_chars(38)
    title.get_style_context().add_class('title')
    artist = Gtk.Label(xalign=0, wrap=True)
    artist.set_max_width_chars(42)
    progress = Gtk.ProgressBar(show_text=True)
    controls = Gtk.Box(spacing=10, homogeneous=True)
    message = Gtk.Label(xalign=0, wrap=True)
    message.get_style_context().add_class('muted')
    for child in (selector, title, artist, progress, controls, message):
        box.pack_start(child, False, False, 4)
    players = {}
    handlers = []
    buttons = {}
    alive = [True]

    def current():
        return players.get(selector.get_active_id())

    def action(method):
        player = current()
        if player:
            try:
                getattr(player, method)()
                message.set_text('')
            except GLib.Error as error:
                message.set_text(error.message)
        update()

    for method, caption in [('previous', '⏮'), ('play_pause', '▶'), ('next', '⏭')]:
        button = Gtk.Button(label=caption)
        button.set_tooltip_text(method.replace('_', ' ').capitalize())
        button.connect('clicked', lambda _, method=method: action(method))
        controls.pack_start(button, True, True, 0)
        buttons[method] = button

    def update(*_):
        if not alive[0]:
            return False
        player = current()
        for button in buttons.values():
            button.set_sensitive(False)
        if not player:
            title.set_text('Nothing playing')
            artist.set_text('Start music or a video in an MPRIS player')
            progress.set_fraction(0)
            progress.set_text('—')
            return True
        try:
            meta = player.props.metadata.unpack() if player.props.metadata else {}
            title.set_text(str(meta.get('xesam:title') or player.props.player_name))
            artists = meta.get('xesam:artist') or []
            artist.set_text(' · '.join(filter(None, [', '.join(artists) if isinstance(artists, list) else str(artists), str(meta.get('xesam:album') or '')])))
            playing = player.props.playback_status.value_nick.lower() == 'playing'
            buttons['play_pause'].set_label('⏸' if playing else '▶')
            buttons['play_pause'].set_tooltip_text('Pause' if playing else 'Play')
            for method, capable in [('previous', player.props.can_go_previous), ('next', player.props.can_go_next), ('play_pause', player.props.can_pause if playing else player.props.can_play)]:
                buttons[method].set_sensitive(player.props.can_control and capable)
            length = max(0, int(meta.get('mpris:length') or 0))
            position = max(0, player.get_position())
            progress.set_fraction(min(1, position / length) if length else 0)
            def stamp(value):
                seconds = value // 1000000
                return f'{seconds // 60}:{seconds % 60:02}'
            progress.set_text(stamp(position) + (' / ' + stamp(length) if length else ' · Live'))
        except (GLib.Error, ValueError, TypeError):
            message.set_text('Player unavailable')
        return True

    def rebuild(*_):
        selected = selector.get_active_id()
        selector.remove_all()
        players.clear()
        for player in manager.props.players:
            players[player.props.player_instance] = player
            selector.append(player.props.player_instance, player.props.player_instance)
        if selected in players:
            selector.set_active_id(selected)
        else:
            selector.set_active(0)
        update()

    def attach(_, name):
        try:
            player = Playerctl.Player.new_from_name(name)
            manager.manage_player(player)
        except GLib.Error:
            return
        rebuild()

    handlers.append(manager.connect('name-appeared', attach))
    handlers.append(manager.connect('player-vanished', rebuild))
    for name in manager.props.player_names:
        attach(manager, name)
    selector.connect('changed', update)
    update()
    timer = GLib.timeout_add_seconds(1, update)

    def stop(*_):
        alive[0] = False
        GLib.source_remove(timer)
        for handler in handlers:
            manager.disconnect(handler)
        players.clear()
    box.connect('destroy', stop)
