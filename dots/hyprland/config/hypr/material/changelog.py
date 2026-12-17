"""Paginated public release notes and development history for About."""
import json
import re
import threading
import dots_update

PAGE = 15


def entries(mode, page):
    if mode not in ('releases', 'commits') or page < 1:
        raise ValueError('Invalid changelog page')
    url = f'{dots_update.API}/{mode}?per_page={PAGE}&page={page}'
    data = json.loads(dots_update.fetch(url, 4*1024**2, 12))
    rows = []
    for row in data:
        if mode == 'releases':
            if row.get('draft'):
                continue
            tag = row['tag_name']
            name = row.get('name')
            title = tag if not name or name == tag else f'{tag} · {name}'
            if row.get('prerelease'):
                title += ' · Preview'
            date = row.get('published_at') or ''
            body = row.get('body') or 'No release notes.'
            body = re.sub(r'^#{1,6}\s+', '', body, flags=re.M).replace('**', '')
            body = re.sub(r'^[-*] ', '• ', body, flags=re.M)
        else:
            commit = row['commit']
            title, _, body = commit['message'].partition('\n')
            date = commit['author']['date']
            title = f"{row['sha'][:7]} · {title}"
        link = row.get('html_url') or ''
        rows.append((title, date[:10], body.strip(), link if link.startswith('https://github.com/') else ''))
    return rows, len(data) == PAGE


def attach(app):
    from gi.repository import Gtk, GLib
    card, inner = app.card()
    app.content.pack_start(card, False, False, 0)
    heading = Gtk.Expander(label='Changelog')
    inner.pack_start(heading, False, False, 0)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.set_margin_top(12)
    heading.add(box)
    top = Gtk.Box(spacing=10)
    mode = Gtk.ComboBoxText()
    mode.append('releases', 'Releases')
    mode.append('commits', 'Commits')
    mode.set_active(0)
    search = Gtk.SearchEntry(placeholder_text='Search loaded history')
    top.pack_start(mode, False, False, 0)
    top.pack_start(search, True, True, 0)
    box.pack_start(top, False, False, 0)
    status = app.label('', 'row-desc')
    listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.pack_start(status, False, False, 0)
    box.pack_start(listing, False, False, 0)
    rows = []
    page = 0

    def render(*_):
        for child in listing.get_children():
            child.destroy()
        query = search.get_text().strip().casefold()
        for title, date, body, url in rows:
            if query not in ' '.join((title, date, body)).casefold():
                continue
            listing.pack_start(app.divider(), False, False, 0)
            listing.pack_start(app.label(date, 'eyebrow'), False, False, 0)
            for value, style in ((title, 'row-title'), (body, 'row-desc')):
                if value:
                    label = app.label(value, style)
                    label.set_selectable(True)
                    listing.pack_start(label, False, False, 0)
            if url:
                link = Gtk.LinkButton.new_with_label(url, 'Open on GitHub ↗')
                link.set_halign(Gtk.Align.START)
                listing.pack_start(link, False, False, 0)
        if rows and not listing.get_children():
            listing.pack_start(app.label('No matching entries', 'muted'), False, False, 0)
        listing.show_all()

    def done(result):
        nonlocal page
        if card.get_parent() is None:
            return False
        mode.set_sensitive(True)
        more.set_sensitive(True)
        if result is None:
            status.set_text('Could not load history. Check your connection or GitHub rate limit.')
            more.set_label('Retry')
            return False
        batch, has_next = result
        page += 1
        rows.extend(batch)
        status.set_text(f'{len(rows)} entries · newest first' if rows else 'No entries yet.')
        more.set_visible(has_next)
        more.set_label('Load older entries')
        render()
        return False

    def load(*_):
        selected, target = mode.get_active_id(), page + 1
        mode.set_sensitive(False)
        more.set_sensitive(False)
        if more.get_parent() is None:
            box.pack_start(more, False, False, 0)
        more.show()
        status.set_text('Loading GitHub history…')
        def query():
            try:
                result = entries(selected, target)
            except Exception:
                result = None
            GLib.idle_add(done, result)
        threading.Thread(target=query, daemon=True).start()

    def reset(*_):
        nonlocal page
        page = 0
        rows.clear()
        search.set_text('')
        render()
        load()

    more = app.button('Load older entries', load)
    more.set_no_show_all(True)
    mode.connect('changed', reset)
    search.connect('search-changed', render)
    heading.connect('notify::expanded', lambda *_: load() if heading.get_expanded() and not page and mode.get_sensitive() else None)
