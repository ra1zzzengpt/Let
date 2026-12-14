import base64
import os
from pathlib import Path
import shutil
import subprocess
import signal
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import clipboard_history as history

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aXioAAAAASUVORK5CYII=')


class ClipboardTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cliphist'), 'cliphist unavailable')
    def test_text_image_roundtrip_and_pins(self):
        with tempfile.TemporaryDirectory() as root, patch.object(history, 'CACHE', Path(root)/'cache'), patch.object(history, 'PINS', Path(root)/'pins'):
            history.command('store', b'Test text\nsecond line')
            history.command('store', PNG)
            rows=history.entries()
            self.assertEqual(len(rows),2)
            image=next(row for row in rows if row['image'])
            self.assertEqual(history.decode(image),PNG)
            history.pin(image);history.remove(image)
            pinned=next(row for row in history.entries() if row['pin'])
            self.assertEqual(history.decode(pinned),PNG)
            self.assertEqual(os.stat(history.pin_path(pinned['pin'])).st_mode & 0o777, 0o600)
            history.remove(pinned)
            self.assertFalse(any(row['pin'] for row in history.entries()))

    def test_copy_returns_while_selection_owner_is_alive(self):
        # Reproduce wl-copy: the parent exits, its child keeps inherited FDs.
        real_run = subprocess.run
        with tempfile.TemporaryDirectory() as root:
            pidfile = Path(root) / 'owner.pid'
            script = ("import os,sys,time; sys.stdin.buffer.read(); pid=os.fork(); "
                      "open(sys.argv[1], 'w').write(str(pid)) if pid else None; "
                      "time.sleep(10) if not pid else None")
            def run(args, **kwargs):
                kwargs['timeout'] = 1
                return real_run([sys.executable, '-c', script, str(pidfile)], **kwargs)
            try:
                with patch.object(history, 'decode', return_value=b'test'), patch.object(history.subprocess, 'run', side_effect=run):
                    history.copy({})
                os.kill(int(pidfile.read_text()), 0)
            finally:
                if pidfile.exists():
                    try:
                        os.kill(int(pidfile.read_text()), signal.SIGTERM)
                    except ProcessLookupError:
                        pass

    def test_decode_failure_never_copies(self):
        with patch.object(history,'decode',side_effect=ValueError('bad')),patch.object(history.subprocess,'run') as run:
            with self.assertRaises(ValueError):history.copy({})
            run.assert_not_called()

    def test_image_mime_and_safe_pin_path(self):
        self.assertEqual(history.mime(PNG),'image/png')
        with self.assertRaises(ValueError):history.pin_path('../file')
        with patch.object(history,'decode',return_value=PNG),patch.object(history.subprocess,'run') as run:
            run.return_value.returncode=0
            history.copy({})
            self.assertEqual(run.call_args.args[0],['wl-copy','--type','image/png'])
            self.assertEqual(run.call_args.kwargs['input'], PNG)
