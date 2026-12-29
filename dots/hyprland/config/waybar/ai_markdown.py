"""Parse CommonMark locally with MD4C, then build native GTK message blocks.

No web view: raw HTML is disabled, only our own inline markup reaches Pango,
and image references are labels, never requests for local or remote content.
"""
import ctypes as c
from html import escape
import re
from urllib.parse import urlsplit
from uuid import uuid4
from xml.etree import ElementTree as ET

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Pango

from dashboard_ui import label, pack, styled

# Stable md4c.h flags: URL autolinks, no HTML, tables, strike-through, tasks.
MD_FLAGS = 0x04 | 0x60 | 0x100 | 0x200 | 0x800
MD_HTML_FLAG_XHTML = 0x08
_OUTPUT = c.CFUNCTYPE(None, c.c_void_p, c.c_uint, c.c_void_p)
_BLOCKS = {'p', 'blockquote', 'ul', 'ol', 'pre', 'hr', 'table', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
_STYLES = {'strong': 'b', 'em': 'i', 'del': 's', 'code': 'tt'}
_LANGUAGES = {
    'py': 'python3', 'python': 'python3', 'bash': 'sh', 'shell': 'sh', 'zsh': 'sh',
    'c++': 'cpp', 'c#': 'c-sharp', 'cs': 'c-sharp', 'javascript': 'js', 'typescript': 'typescript',
    'ts': 'typescript', 'rs': 'rust', 'rb': 'ruby', 'dockerfile': 'docker', 'yml': 'yaml',
}


def _protect_tabs(text, marker):
    # MD4C expands leading tabs even inside fences. Preserve them in e.g. Makefiles.
    if '\t' not in text:
        return text
    lines = text.split('\n')
    fence = None
    for i, line in enumerate(lines):
        if fence:
            if fence.fullmatch(line):
                fence = None
            else:
                lines[i] = line.replace('\t', marker)
        else:
            match = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
            if match:
                token = match[1]
                fence = re.compile(r' {0,3}' + token[0] + '{' + str(len(token)) + r',}[ \t]*')
    return '\n'.join(lines)


def parse(text):
    """Run in the reply worker. Fall back to selectable plaintext for oversized trees."""
    if len(text) > 128_000:
        return None
    marker = '\ue000' + uuid4().hex if '\t' in text else '\t'
    data = _protect_tabs(text.replace('\r\n', '\n'), marker).encode('utf-8', 'replace')
    output = bytearray()

    @_OUTPUT
    def write(ptr, size, _):
        if len(output) <= 1024 * 1024:
            output.extend(c.string_at(ptr, size))

    try:
        render = c.CDLL('libmd4c-html.so.0').md_html
        render.argtypes = [c.c_char_p, c.c_uint, _OUTPUT, c.c_void_p, c.c_uint, c.c_uint]
        render.restype = c.c_int
        if render(data, len(data), write, None, MD_FLAGS, MD_HTML_FLAG_XHTML) or len(output) > 1024 * 1024:
            return None
        root = ET.fromstring('<doc>' + output.decode().replace(marker, '\t') + '</doc>')
    except (OSError, AttributeError, ET.ParseError, UnicodeError):
        return None
    # Bound native widget allocation and recursion even for machine-generated replies.
    pending = [(root, 0)]
    blocks = 0
    while pending:
        node, depth = pending.pop()
        if node.tag in _BLOCKS or node.tag in ('li', 'td', 'th'):
            blocks += 1
        if depth > 32 or blocks > 400:
            return None
        pending.extend((child, depth + 1) for child in node)
    return root


def _inline(node):
    tag = node.tag
    if tag == 'br':
        return '\n'
    if tag == 'img':
        return escape(node.get('alt') or '[image]')
    if tag == 'input':
        return '☑ ' if node.get('checked') else '☐ '
    text = escape(node.text or '') + ''.join(_inline(child) + escape(child.tail or '') for child in node)
    if tag in _STYLES:
        style = _STYLES[tag]
        return f'<{style}>{text}</{style}>'
    if tag == 'a':
        url = node.get('href', '')
        try:
            parts = urlsplit(url)
            if parts.scheme in ('https', 'http') and parts.hostname and not parts.username:
                return f'<a href="{escape(url)}" title="{escape(url)}">{text}</a>'
        except ValueError:
            pass
    return text


def _text(parent, markup, style='ai-body'):
    item = styled(Gtk.Label(xalign=0, yalign=0), style)
    item.set_selectable(True)
    item.set_line_wrap(True)
    item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    item.set_max_width_chars(40)
    item.set_markup(markup)
    if parent is not None:
        pack(parent, item)
    return item


def _source_view(language, code):
    try:
        gi.require_version('GtkSource', '4')
        from gi.repository import GtkSource
    except (ImportError, ValueError):
        view = Gtk.TextView()
    else:
        view = GtkSource.View()
        buffer = view.get_buffer()
        language = language.lower()
        syntax = GtkSource.LanguageManager.get_default().get_language(_LANGUAGES.get(language, language))
        if syntax and len(code) < 64000:
            buffer.set_language(syntax)
        buffer.set_style_scheme(GtkSource.StyleSchemeManager.get_default().get_scheme('oblivion'))
        view.set_tab_width(4)
    view.set_editable(False)
    view.set_cursor_visible(False)
    view.set_monospace(True)
    view.set_wrap_mode(Gtk.WrapMode.NONE)
    view.get_buffer().set_text(code)
    view.get_accessible().set_name(language or 'Code')
    return styled(view, 'ai-source')


def _code(parent, node, copy_button):
    fragment = node.find('code')
    if fragment is None:
        return
    language = fragment.get('class', '').removeprefix('language-')
    code = (fragment.text or '').removesuffix('\n')
    card = pack(parent, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), 'ai-code'))
    header = pack(card, Gtk.Box(spacing=6))
    title = label(header, language or 'Code', 'ai-author', True)
    title.set_ellipsize(Pango.EllipsizeMode.END)
    copy_button(header, 'Copy code', code)
    scroll = pack(card, Gtk.ScrolledWindow())
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.set_min_content_height(min(320, 24 + 19 * (1 + code.count('\n'))))
    scroll.add(_source_view(language, code))


def _table(parent, node):
    scroll = pack(parent, Gtk.ScrolledWindow())
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
    grid = Gtk.Grid(row_spacing=2, column_spacing=2)
    scroll.add(grid)
    for row, tr in enumerate(node.iter('tr')):
        for column, cell in enumerate(tr):
            item = _text(None, _inline(cell), 'ai-cell')
            item.set_width_chars(10)
            item.set_max_width_chars(22)
            item.set_xalign({'center': 0.5, 'right': 1}.get(cell.get('align'), 0))
            if cell.tag == 'th':
                styled(item, 'ai-author')
            grid.attach(item, column, row, 1, 1)


def _list(parent, node, copy_button):
    ordered = node.tag == 'ol'
    for number, item in enumerate(node, int(node.get('start', '1'))):
        row = pack(parent, Gtk.Box(spacing=6))
        if item.get('class') != 'task-list-item':
            label(row, f'{number}.' if ordered else '•', 'ai-author').set_valign(Gtk.Align.START)
        body = pack(row, Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), True)
        # A tight list contains inline text directly in <li>, followed by nested blocks.
        markup = escape(item.text or '')
        for child in item:
            if child.tag in _BLOCKS:
                if markup.strip():
                    _text(body, markup.strip())
                markup = ''
                _block(body, child, copy_button)
            else:
                markup += _inline(child)
            markup += escape(child.tail or '')
        if markup.strip():
            _text(body, markup.strip())


def _block(parent, node, copy_button):
    tag = node.tag
    if tag == 'pre':
        _code(parent, node, copy_button)
    elif tag == 'table':
        _table(parent, node)
    elif tag in ('ul', 'ol'):
        _list(parent, node, copy_button)
    elif tag == 'blockquote':
        quote = pack(parent, styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), 'ai-quote'))
        render(quote, node, copy_button)
    elif tag == 'hr':
        pack(parent, Gtk.Separator())
    else:
        item = _text(parent, _inline(node))
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            styled(item, 'ai-heading' if tag in ('h1', 'h2') else 'ai-subheading')


def render(parent, document, copy_button):
    for block in document:
        _block(parent, block, copy_button)
