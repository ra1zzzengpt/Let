"""Centered dual-pane translator popup in the shared Let Material style."""
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Pango', '1.0')
from gi.repository import Gdk, GLib, Gtk, Pango

from dashboard_ui import button, color, label, pack, short, styled
import palettes
import translator

IMAGE_TYPES = ('image/png', 'image/jpeg', 'image/webp', 'image/bmp', 'image/tiff', 'image/gif')
DEBOUNCE_MS = 450
COPY_FEEDBACK_MS = 1500
PROVIDER_LABELS = {
    'google': 'Google Translate',
    'deepseek': 'DeepSeek',
}


def provider_label(provider):
    return PROVIDER_LABELS.get(provider, str(provider).title())


def language_items(languages):
    return sorted(languages.items(), key=lambda item: item[1].casefold())


def panel_geometry(monitor):
    geometry = monitor.get_geometry() if monitor else None
    screen_w = geometry.width if geometry else 1280
    screen_h = geometry.height if geometry else 800
    width = min(940, max(320, screen_w - 48))
    height = min(540, max(320, screen_h - 108))
    stacked = width < 680
    compact = not stacked and (width < 800 or height < 460)
    return width, height, stacked, compact


def settings_script_path():
    xdg = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config')) / 'hypr/material/settings.py'
    if xdg.is_file():
        return xdg
    return Path(__file__).resolve().parent.parent / 'hypr/material/settings.py'


def _rounded_rect(cr, x, y, width, height, radius):
    cr.new_sub_path()
    cr.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    cr.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    cr.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    cr.arc(x + radius, y + radius, radius, math.pi, math.pi * 1.5)
    cr.close_path()


def draw_emblem(area, cr, colors):
    """Draw a quiet palette-aware translator badge matching the Let popups."""
    size = min(area.get_allocated_width(), area.get_allocated_height()) or 30
    _, _, raised, accent, *_ = colors
    _rounded_rect(cr, 0, 0, size, size, size * 0.34)
    color(cr, raised)
    cr.fill()
    color(cr, accent, 0.22)
    cr.set_line_width(1.2)
    _rounded_rect(cr, 0.6, 0.6, size - 1.2, size - 1.2, size * 0.34)
    cr.stroke()
    color(cr, accent)
    cr.set_line_width(max(1.5, size * 0.07))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    # Two opposing arrows representing source -> target translation.
    left, right = size * 0.26, size * 0.74
    top_y, bot_y = size * 0.37, size * 0.63
    head = size * 0.11
    cr.move_to(left, top_y)
    cr.line_to(right, top_y)
    cr.move_to(right - head, top_y - head)
    cr.line_to(right, top_y)
    cr.line_to(right - head, top_y + head)
    cr.move_to(right, bot_y)
    cr.line_to(left, bot_y)
    cr.move_to(left + head, bot_y - head)
    cr.line_to(left, bot_y)
    cr.line_to(left + head, bot_y + head)
    cr.stroke()
    return False


def _wl_copy(text):
    """Write UTF-8 text to Wayland clipboard via wl-copy without leaking pipes."""
    try:
        with tempfile.TemporaryFile() as errors:
            result = subprocess.run(
                ['wl-copy', '--type', 'text/plain;charset=utf-8'],
                input=text.encode('utf-8'),
                stdout=subprocess.DEVNULL,
                stderr=errors,
                timeout=4,
            )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


class TranslatorPanel:
    """Dual-pane Material translator with debounced auto-translate and bounded worker."""

    def __init__(self, win, box, close, monitor):
        self.win = win
        self.box = box
        self.monitor = monitor
        self.closed = False
        self.loading = False
        self._updating = False
        self.generation = 0
        self.copy_generation = 0
        self.paste_generation = 0
        self.debounce_timer = None
        self.copy_timer = None
        self.detected = None
        self._lock = threading.Lock()
        self._worker_active = False
        self._pending_job = None
        self._copy_lock = threading.Lock()
        self._copy_active = False
        self._pending_copy = None

        self.languages = dict(translator.LANGUAGES)
        self.max_chars = int(getattr(translator, 'MAX_CHARS', 5000))
        self.colors = palettes.PALETTES[palettes.selected()]
        self._load_state()

        width, height, stacked, compact = panel_geometry(monitor)
        styled(styled(box, 'dashboard'), 'translator')
        if compact:
            styled(box, 'translator-compact')
        box.set_size_request(width, height)

        # Header: emblem, title, active service badge, Settings shortcut, shared close.
        header = pack(box, Gtk.Box(spacing=10))
        emblem = Gtk.DrawingArea()
        emblem.set_size_request(30, 30)
        emblem.set_valign(Gtk.Align.CENTER)
        emblem.connect('draw', draw_emblem, self.colors)
        pack(header, emblem)
        label(header, 'Translator', 'popup-heading', expand=True)

        self.service_pill = styled(Gtk.Box(spacing=6), 'translator-service')
        self.service_pill.set_valign(Gtk.Align.CENTER)
        label(self.service_pill, '●', 'translator-service-dot')
        self.service_label = label(self.service_pill, provider_label(self.provider), 'translator-service-name')
        self.service_pill.set_tooltip_text(f'Active translation service: {provider_label(self.provider)}')
        pack(header, self.service_pill)

        self.settings_btn = styled(Gtk.Button(label='Settings'), 'translator-ghost')
        self.settings_btn.set_valign(Gtk.Align.CENTER)
        self.settings_btn.set_tooltip_text('Open Let Settings → Services → Translator')
        self.settings_btn.get_accessible().set_name('Translator settings')
        self.settings_btn.connect('clicked', lambda _: self.open_settings())
        pack(header, self.settings_btn)
        header.pack_end(close, False, False, 0)

        # Language selection bar: Source combo, Swap button, Target combo.
        lang_bar = pack(box, styled(Gtk.Box(spacing=8), 'translator-bar'))
        self.source_combo = Gtk.ComboBoxText()
        self.source_combo.set_hexpand(True)
        Gtk.Widget.set_focus_on_click(self.source_combo, False)
        self.source_combo.get_accessible().set_name('Source language')
        self.source_combo.append('auto', 'Auto-detect')
        ordered = language_items(self.languages)
        for code, name in ordered:
            self.source_combo.append(code, name)
        pack(lang_bar, self.source_combo, expand=True)

        self.swap_btn = styled(Gtk.Button(label='⇄'), 'translator-swap')
        self.swap_btn.set_tooltip_text('Swap languages and text')
        self.swap_btn.get_accessible().set_name('Swap languages and text')
        self.swap_btn.connect('clicked', lambda _: self.swap())
        pack(lang_bar, self.swap_btn)

        self.target_combo = Gtk.ComboBoxText()
        self.target_combo.set_hexpand(True)
        Gtk.Widget.set_focus_on_click(self.target_combo, False)
        self.target_combo.get_accessible().set_name('Target language')
        for code, name in ordered:
            self.target_combo.append(code, name)
        pack(lang_bar, self.target_combo, expand=True)

        self._updating = True
        self.source_combo.set_active_id(self.source)
        self.target_combo.set_active_id(self.target)
        self._updating = False
        self.source_combo.connect('changed', self._on_source_changed)
        self.target_combo.connect('changed', self._on_target_changed)

        # Two side-by-side (or stacked on portrait displays) multiline panes.
        panes = pack(
            box,
            Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL if stacked else Gtk.Orientation.HORIZONTAL,
                spacing=12,
                homogeneous=True,
            ),
            expand=True,
        )

        # Left pane: editable input with autofocus.
        self.source_card = pack(
            panes,
            styled(styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'translator-pane'), 'translator-source'),
            expand=True,
        )
        source_top = pack(self.source_card, Gtk.Box(spacing=6))
        self.source_heading = short(label(source_top, '', 'translator-pane-title', expand=True), 28)
        self.counter_label = label(source_top, f'0 / {self.max_chars:,}', 'translator-counter')
        self.image_btn = styled(button(source_top, 'Paste image', self.paste), 'translator-chip')
        self.image_btn.set_tooltip_text('Read clipboard image locally (Ctrl+V). Only text is sent for translation.')
        self.clear_btn = styled(button(source_top, 'Clear', self.clear), 'translator-chip')
        self.clear_btn.set_tooltip_text('Clear text')

        self.input_view, self.input_buffer, self.input_placeholder = self._build_text_area(
            self.source_card,
            editable=True,
            placeholder='Type or paste text or an image (Ctrl+V)…',
            accessible_name='Source text',
        )
        self.input_buffer.connect('changed', self._on_input_changed)
        self.input_view.connect('paste-clipboard', self.paste)
        self.input_view.connect('key-press-event', self._on_key_press)
        self.input_view.connect('focus-in-event', self._on_input_focus, True)
        self.input_view.connect('focus-out-event', self._on_input_focus, False)

        # Right pane: selectable read-only translation.
        self.target_card = pack(
            panes,
            styled(styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), 'translator-pane'), 'translator-target'),
            expand=True,
        )
        target_top = pack(self.target_card, Gtk.Box(spacing=6))
        self.target_heading = short(label(target_top, '', 'translator-pane-title', expand=True), 28)
        self.spinner = Gtk.Spinner()
        self.spinner.set_no_show_all(True)
        self.spinner.hide()
        pack(target_top, self.spinner)
        self.copy_btn = styled(button(target_top, 'Copy', self.copy_result), 'translator-chip')
        self.copy_btn.set_tooltip_text('Copy translation to clipboard')

        self.output_view, self.output_buffer, self.output_placeholder = self._build_text_area(
            self.target_card,
            editable=False,
            placeholder='Translation will appear here',
            accessible_name='Translated text',
        )

        # Footer: status/error line + Translate button.
        footer = pack(box, styled(Gtk.Box(spacing=10), 'translator-footer'))
        self.status_label = label(footer, '', 'translator-status', expand=True)
        self.status_label.set_line_wrap(True)
        self.status_label.set_lines(2)
        self.status_label.set_ellipsize(Pango.EllipsizeMode.END)

        self.translate_btn = styled(styled(button(footer, 'Translate', self.translate_now), 'primary'), 'translator-primary')
        self.translate_btn.set_tooltip_text('Translate now (Ctrl+Enter)')

        win.connect('key-press-event', self._on_key_press)
        win.connect('destroy', self.close)
        box.connect('destroy', self.close)
        win.connect('map', self._focus_input)
        GLib.idle_add(self._focus_input)

        self._sync_headers()
        self._sync_controls()
        self._set_idle_status()

    def _load_state(self):
        try:
            prefs = translator.load_preferences()
        except (OSError, ValueError, TypeError):
            prefs = {}
        provider = prefs.get('provider', 'google')
        self.provider = provider if provider in ('google', 'deepseek') else 'google'
        source = prefs.get('source', 'auto')
        self.source = source if (source == 'auto' or source in self.languages) else 'auto'
        default_target = 'ru' if 'ru' in self.languages else next(iter(self.languages))
        target = prefs.get('target', default_target)
        self.target = target if target in self.languages else default_target
        self.auto_translate = bool(prefs.get('auto_translate', True))

    def _build_text_area(self, parent, editable, placeholder, accessible_name):
        overlay = pack(parent, Gtk.Overlay(), expand=True)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_hexpand(True)
        scroll.set_vexpand(True)
        view = Gtk.TextView()
        view.set_editable(editable)
        view.set_cursor_visible(editable)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.set_accepts_tab(False)
        view.set_left_margin(4)
        view.set_right_margin(4)
        view.set_top_margin(4)
        view.set_bottom_margin(4)
        view.get_accessible().set_name(accessible_name)
        scroll.add(view)
        overlay.add(scroll)

        hint = styled(Gtk.Label(label=placeholder, xalign=0, yalign=0), 'translator-placeholder')
        hint.set_halign(Gtk.Align.START)
        hint.set_valign(Gtk.Align.START)
        hint.set_margin_start(6)
        hint.set_margin_top(4)
        hint.set_line_wrap(True)
        hint.set_no_show_all(True)
        hint.show()
        overlay.add_overlay(hint)
        overlay.set_overlay_pass_through(hint, True)
        return view, view.get_buffer(), hint

    def _focus_input(self, *_):
        if not self.closed:
            self.input_view.grab_focus()
        return False

    def _on_input_focus(self, _widget, _event, focused):
        ctx = self.source_card.get_style_context()
        (ctx.add_class if focused else ctx.remove_class)('translator-focused')
        return False

    def _get_text(self, text_buffer):
        return text_buffer.get_text(text_buffer.get_start_iter(), text_buffer.get_end_iter(), False)

    def _get_input_text(self):
        return self._get_text(self.input_buffer)

    def _get_output_text(self):
        return self._get_text(self.output_buffer)

    def _set_status(self, message, error=False):
        ctx = self.status_label.get_style_context()
        (ctx.add_class if error else ctx.remove_class)('translator-error')
        self.status_label.set_text(message)
        self.status_label.set_tooltip_text(message)

    def _set_idle_status(self):
        has_key = getattr(translator, 'has_api_key', None)
        if self.provider == 'deepseek' and callable(has_key):
            try:
                if not has_key():
                    self._set_status('DeepSeek API key not configured — open Settings to add one.', error=True)
                    return
            except OSError:
                pass
        if self.auto_translate:
            self._set_status('Auto-translate sends text after a pause  ·  Ctrl+Enter to translate now')
        else:
            self._set_status('Press Ctrl+Enter or Translate')

    def _set_loading(self, active):
        self.loading = active
        if active:
            self.translate_btn.set_sensitive(False)
            self.spinner.show()
            self.spinner.start()
            if not self._get_output_text():
                self.output_placeholder.set_text('Translating…')
        else:
            self.spinner.stop()
            self.spinner.hide()
            self.output_placeholder.set_text('Translation will appear here')

    def _cancel_debounce(self):
        if self.debounce_timer is not None:
            GLib.source_remove(self.debounce_timer)
            self.debounce_timer = None

    def _cancel_copy_timer(self):
        if self.copy_timer is not None:
            GLib.source_remove(self.copy_timer)
            self.copy_timer = None

    def _invalidate_pending(self):
        self._cancel_debounce()
        self.generation += 1
        self.paste_generation += 1
        with self._lock:
            self._pending_job = None

    def _swap_target_code(self):
        if self.source == 'auto':
            if self.detected and self.detected != self.target:
                return self.detected
            # Allow reversing the default Auto → Russian pair before typing.
            return 'en' if self.target != 'en' else 'ru'
        return self.source if self.source != self.target else None

    def _sync_headers(self):
        if self.source == 'auto':
            if self.detected and self.detected in self.languages:
                src_title = f'Auto · {self.languages[self.detected]}'
            else:
                src_title = 'Auto-detect'
        else:
            src_title = self.languages.get(self.source, self.source)
        self.source_heading.set_text(src_title)
        self.source_heading.set_tooltip_text(src_title)
        tgt_title = self.languages.get(self.target, self.target)
        self.target_heading.set_text(tgt_title)
        self.target_heading.set_tooltip_text(tgt_title)

        reverse = self._swap_target_code()
        self.swap_btn.set_sensitive(reverse is not None)
        self.swap_btn.set_tooltip_text(
            f'Swap: {tgt_title} → {self.languages[reverse]}' if reverse else 'Select different languages'
        )

    def _sync_controls(self):
        text = self._get_input_text()
        output = self._get_output_text()
        length = len(text)
        over = length > self.max_chars
        self.counter_label.set_text(f'{length:,} / {self.max_chars:,}')
        ctx = self.counter_label.get_style_context()
        (ctx.add_class if over else ctx.remove_class)('translator-counter-over')
        self.input_placeholder.set_visible(length == 0)
        self.output_placeholder.set_visible(len(output) == 0)
        self.clear_btn.set_sensitive(length > 0 or len(output) > 0)
        self.copy_btn.set_sensitive(bool(output.strip()))
        self.translate_btn.set_sensitive(bool(text.strip()) and not over)

    def _save_prefs(self, **changes):
        try:
            translator.save_preferences(**changes)
        except (OSError, ValueError, TypeError):
            pass

    def _on_key_press(self, _widget, event):
        if (event.state & Gdk.ModifierType.CONTROL_MASK) and event.keyval in (
            Gdk.KEY_Return,
            Gdk.KEY_KP_Enter,
            Gdk.KEY_ISO_Enter,
        ):
            self.translate_now()
            return True
        return False

    def paste(self, view=None):
        # The TextView signal handles keyboard paste; the image button is image-only.
        if view is not None:
            view.stop_emission_by_name('paste-clipboard')
        if self.closed:
            return
        self.paste_generation += 1
        request = self.paste_generation
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

        def targets_ready(clipboard, targets, *_):
            if self.closed or request != self.paste_generation:
                return
            offered = {atom.name(): atom for atom in targets or ()}
            target = next((offered[mime] for mime in IMAGE_TYPES if mime in offered), None)
            if target is None:
                if view is not None:
                    self.input_buffer.paste_clipboard(clipboard, None, True)
                else:
                    self._set_status('Copy an image or screenshot first.', error=True)
                return
            self._invalidate_pending()
            self._set_loading(True)
            self.clear_btn.set_sensitive(True)
            self.output_placeholder.set_text('Reading image…')
            self._set_status('Reading text from image locally…')
            clipboard.request_contents(target, self._image_ready, self.generation)

        clipboard.request_targets(targets_ready)

    def _image_ready(self, _clipboard, selection, gen):
        if self.closed or gen != self.generation:
            return
        size = selection.get_length()
        if size <= 0:
            self._finish_image(gen, None, 'Could not read the clipboard image.')
        elif size > translator.MAX_IMAGE_BYTES:
            self._finish_image(gen, None, 'Image is too large. Paste a smaller crop.')
        else:
            self._queue_job(self._read_image, gen, selection.get_data(), self.source)

    def _read_image(self, gen, data, source):
        try:
            text = translator.recognize_image(data, source)
            error = None
        except translator.TranslationError as exc:
            text, error = None, str(exc)
        except Exception:
            text, error = None, 'Could not read the image. Try copying a screenshot.'
        GLib.idle_add(self._finish_image, gen, text, error)

    def _finish_image(self, gen, text, error):
        if self.closed or gen != self.generation:
            return False
        self._set_loading(False)
        if error:
            self._sync_controls()
            self._set_status(error, error=True)
            return False
        # Like a text paste, replace only the selection. The changed signal enforces
        # the same length limit and manual/automatic translation policy as typing.
        self.input_buffer.delete_selection(True, True)
        self.input_buffer.insert_at_cursor(text)
        self.input_view.scroll_mark_onscreen(self.input_buffer.get_insert())
        self.input_view.grab_focus()
        return False

    def _reset_result(self):
        # Never copy or swap a translation belonging to a previous input/pair.
        self._invalidate_pending()
        self.detected = None
        self._set_loading(False)
        self.output_buffer.set_text('')
        self._sync_headers()
        self._sync_controls()

    def _on_input_changed(self, *_):
        if self._updating or self.closed:
            return
        self._reset_result()
        text = self._get_input_text()
        if not text.strip():
            self._set_idle_status()
            return
        if len(text) > self.max_chars:
            self._set_status(
                f'Text exceeds the {self.max_chars:,}-character limit.',
                error=True,
            )
            return
        if self.auto_translate:
            self._set_status('Waiting to translate…')
            self._schedule_debounce()
        else:
            self._set_status('Press Ctrl+Enter or Translate')

    def _schedule_debounce(self):
        self._cancel_debounce()
        gen = self.generation
        self.debounce_timer = GLib.timeout_add(DEBOUNCE_MS, self._on_debounce, gen)

    def _on_debounce(self, gen):
        self.debounce_timer = None
        if self.closed or gen != self.generation:
            return False
        self._start_translation()
        return False

    def _on_source_changed(self, combo):
        if self._updating or self.closed:
            return
        selected = combo.get_active_id()
        if not selected or selected == self.source:
            return
        previous_source = self.source
        self.source = selected
        if self.source == self.target:
            self.target = previous_source if previous_source != 'auto' else ('en' if selected != 'en' else 'ru')
            self._updating = True
            self.target_combo.set_active_id(self.target)
            self._updating = False
        self._after_language_change()

    def _on_target_changed(self, combo):
        if self._updating or self.closed:
            return
        selected = combo.get_active_id()
        if not selected or selected == self.target:
            return
        previous_target = self.target
        self.target = selected
        if self.source != 'auto' and self.target == self.source:
            self.source = previous_target
            self._updating = True
            self.source_combo.set_active_id(self.source)
            self._updating = False
        self._after_language_change()

    def _after_language_change(self):
        self._reset_result()
        self._save_prefs(source=self.source, target=self.target)
        text = self._get_input_text()
        if not text.strip():
            self._set_idle_status()
            return
        if len(text) > self.max_chars:
            self._set_status(f'Text exceeds the {self.max_chars:,}-character limit.', error=True)
            return
        if self.auto_translate:
            self._start_translation()
        else:
            self._set_status('Language changed  ·  Press Ctrl+Enter or Translate')

    def swap(self):
        if self.closed:
            return False
        new_target = self._swap_target_code()
        if not new_target:
            return False
        new_source = self.target
        self._invalidate_pending()
        self._set_loading(False)

        old_input = self._get_input_text()
        old_output = self._get_output_text() if self.source != 'auto' or self.detected == new_target else ''
        self.source = new_source
        self.target = new_target
        self.detected = None

        self._updating = True
        self.source_combo.set_active_id(self.source)
        self.target_combo.set_active_id(self.target)
        if old_output.strip():
            self.input_buffer.set_text(old_output)
            self.output_buffer.set_text(old_input)
        else:
            self.output_buffer.set_text('')
        self._updating = False

        self._save_prefs(source=self.source, target=self.target)
        self._sync_headers()
        self._sync_controls()

        current_input = self._get_input_text()
        if current_input.strip() and len(current_input) <= self.max_chars:
            if old_output.strip():
                self._set_status('Swapped  ·  Ctrl+Enter to translate again')
            elif self.auto_translate:
                self._start_translation()
            else:
                self._set_status('Swapped  ·  Press Ctrl+Enter or Translate')
        elif len(current_input) > self.max_chars:
            self._set_status(f'Text exceeds the {self.max_chars:,}-character limit.', error=True)
        else:
            self._set_idle_status()
        self.input_view.grab_focus()
        return True

    def clear(self):
        if self.closed:
            return
        self._invalidate_pending()
        self._set_loading(False)
        self.detected = None
        self._updating = True
        self.input_buffer.set_text('')
        self.output_buffer.set_text('')
        self._updating = False
        self._sync_headers()
        self._sync_controls()
        self._set_idle_status()
        self.input_view.grab_focus()

    def translate_now(self):
        if self.closed or self.loading:
            return
        text = self._get_input_text()
        if not text.strip():
            self._invalidate_pending()
            self._set_loading(False)
            self._updating = True
            self.output_buffer.set_text('')
            self._updating = False
            self._sync_controls()
            self._set_idle_status()
            return
        if len(text) > self.max_chars:
            self._set_status(f'Text exceeds the {self.max_chars:,}-character limit.', error=True)
            return
        self._invalidate_pending()
        self._start_translation()

    def _start_translation(self):
        if self.closed:
            return
        text = self._get_input_text()
        if not text.strip() or len(text) > self.max_chars:
            return
        gen = self.generation
        source, target, provider = self.source, self.target, self.provider
        self._set_loading(True)
        self._set_status(f'Translating with {provider_label(provider)}…')
        self._queue_job(self._translate, gen, text, source, target, provider)

    def _queue_job(self, task, *args):
        start_thread = False
        with self._lock:
            if self.closed:
                return
            self._pending_job = (task, args)
            if not self._worker_active:
                self._worker_active = True
                start_thread = True
        if start_thread:
            threading.Thread(target=self._translation_worker, daemon=True).start()

    def _translation_worker(self):
        while True:
            with self._lock:
                if self.closed or self._pending_job is None:
                    self._worker_active = False
                    return
                task, args = self._pending_job
                self._pending_job = None
            task(*args)

    def _translate(self, gen, text, source, target, provider):
        try:
            translated, detected = translator.translate(text, source, target, provider)
            error = None
        except translator.TranslationError as exc:
            translated, detected, error = None, None, str(exc)
        except Exception:
            translated, detected, error = None, None, 'Translation failed. Try again.'
        GLib.idle_add(self._finish_translation, gen, source, provider, translated, detected, error)

    def _finish_translation(self, gen, source, provider, translated, detected, error):
        if self.closed or gen != self.generation:
            return False
        self._set_loading(False)
        if error:
            self.detected = None
            self._updating = True
            self.output_buffer.set_text('')
            self._updating = False
            self._sync_headers()
            self._sync_controls()
            self._set_status(error, error=True)
            return False

        self._updating = True
        self.output_buffer.set_text(translated or '')
        self._updating = False
        self.detected = detected if (source == 'auto' and detected in self.languages) else None
        self._sync_headers()
        self._sync_controls()
        service = provider_label(provider)
        if self.detected:
            self._set_status(f'Detected {self.languages[self.detected]}  ·  {service}')
        else:
            self._set_status(f'Translated via {service}')
        return False

    def copy_result(self):
        if self.closed:
            return
        text = self._get_output_text()
        if not text.strip():
            return
        self.copy_generation += 1
        gen = self.copy_generation
        start_thread = False
        with self._copy_lock:
            if self.closed:
                return
            self._pending_copy = (gen, text)
            if not self._copy_active:
                self._copy_active = True
                start_thread = True
        if start_thread:
            threading.Thread(target=self._copy_worker, daemon=True).start()

    def _copy_worker(self):
        while True:
            with self._copy_lock:
                if self.closed or self._pending_copy is None:
                    self._copy_active = False
                    return
                gen, text = self._pending_copy
                self._pending_copy = None
            ok = _wl_copy(text)
            GLib.idle_add(self._finish_copy, gen, ok, None if ok else text)

    def _finish_copy(self, gen, ok, fallback_text):
        if self.closed or gen != self.copy_generation:
            return False
        if not ok and fallback_text is not None:
            try:
                clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
                clipboard.set_text(fallback_text, -1)
                ok = True
            except Exception:
                ok = False
        if ok:
            self.copy_btn.set_label('Copied')
            self._cancel_copy_timer()
            self.copy_timer = GLib.timeout_add(COPY_FEEDBACK_MS, self._reset_copy_label)
        else:
            self._set_status('Could not copy translation to clipboard.', error=True)
        return False

    def _reset_copy_label(self):
        self.copy_timer = None
        if not self.closed:
            self.copy_btn.set_label('Copy')
        return False

    def open_settings(self):
        if self.closed:
            return
        path = settings_script_path()
        if not path.is_file():
            self._set_status('Let Settings is unavailable.', error=True)
            return
        try:
            subprocess.Popen(
                [sys.executable, str(path), '--page', 'translator'],
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            self._set_status('Could not open Let Settings.', error=True)
            return
        self.win.destroy()

    def close(self, *_):
        if self.closed:
            return
        self.closed = True
        self.generation += 1
        self.copy_generation += 1
        self._cancel_debounce()
        self._cancel_copy_timer()
        with self._lock:
            self._pending_job = None
        with self._copy_lock:
            self._pending_copy = None
