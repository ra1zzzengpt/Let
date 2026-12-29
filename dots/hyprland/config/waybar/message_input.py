"""Clipboard and settings actions shared by the chat and translator popups."""
import os
from pathlib import Path
import subprocess
import sys

from gi.repository import Gdk, Gtk

import translator

IMAGE_TYPES = ('image/png', 'image/jpeg', 'image/webp', 'image/bmp', 'image/tiff', 'image/gif')


def copy_text(text):
    """Keep the selection available after the popup exits; run off the GTK thread."""
    try:
        result = subprocess.run(
            ['wl-copy', '--type', 'text/plain;charset=utf-8'], input=text.encode('utf-8'),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def paste(view, current, on_image, on_error):
    """Only query the clipboard on explicit paste. With no view, require an image."""
    if view is not None:
        view.stop_emission_by_name('paste-clipboard')

    def received(_clipboard, selection, *_):
        if not current():
            return
        size = selection.get_length()
        if size <= 0:
            on_error('Could not read the clipboard image.')
        elif size > translator.MAX_IMAGE_BYTES:
            on_error('Image is too large. Paste a smaller crop.')
        else:
            on_image(selection.get_data())

    def targets_ready(clipboard, targets, *_):
        if not current():
            return
        offered = {atom.name(): atom for atom in targets or ()}
        target = next((offered[mime] for mime in IMAGE_TYPES if mime in offered), None)
        if target is not None:
            clipboard.request_contents(target, received, None)
        elif view is not None:
            view.get_buffer().paste_clipboard(clipboard, None, True)
        else:
            on_error('Copy an image or screenshot first.')

    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).request_targets(targets_ready)


def open_settings(page):
    path = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config')) / 'hypr/material/settings.py'
    if not path.is_file():
        path = Path(__file__).resolve().parent.parent / 'hypr/material/settings.py'
    if not path.is_file():
        raise FileNotFoundError
    subprocess.Popen(
        [sys.executable, str(path), '--page', page], start_new_session=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
