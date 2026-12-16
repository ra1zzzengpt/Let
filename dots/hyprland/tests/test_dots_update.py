"""Exercise the complete Settings release path without network or live session IPC."""
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'config/hypr/material'))
import dots_update as updates


class ReleaseTest(unittest.TestCase):
    def test_numeric_tags_only(self):
        self.assertEqual(updates.version('1.0'), updates.version('v1.0.0'))
        self.assertGreater(updates.version('1.10'), updates.version('1.9.9'))
        for tag in ('1.1-beta', 'nightly', '../1.2', '1.0; exit'):
            with self.assertRaises(ValueError):
                updates.version(tag)

    def test_no_release_is_distinct_from_network_error(self):
        with patch.object(updates, 'fetch', side_effect=HTTPError('url', 404, '', {}, None)):
            self.assertIsNone(updates.latest())
        with patch.object(updates, 'fetch', side_effect=TimeoutError()):
            with self.assertRaises(TimeoutError):
                updates.latest()
        for key in ('draft', 'prerelease'):
            with patch.object(updates, 'fetch', return_value=json.dumps({key: True, 'tag_name': '2.0'})):
                self.assertIsNone(updates.latest())

    def test_unsafe_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'checkout'
            data = io.BytesIO()
            with ZipFile(data, 'w') as archive:
                archive.writestr('repo/dots/hyprland/../outside', b'bad')
            with self.assertRaises(ValueError):
                updates.unpack(data.getvalue(), root)
            self.assertFalse((root.parent / 'outside').exists())

    def stage(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.config = folder / 'config'
        self.state = folder / 'state'
        shutil.copytree(ROOT / 'config', self.config, ignore=shutil.ignore_patterns('__pycache__'))
        (self.config / updates.RECEIPT).write_bytes(updates.source_receipt(ROOT, '1.0'))
        self.script = self.config / 'hypr/material/settings.py'
        self.secret = self.config / 'waybar/agent.token'
        self.secret.write_text('personal')
        data = io.BytesIO()
        with ZipFile(data, 'w') as archive:
            files = json.loads((ROOT/'material-update.json').read_text())
            paths = [ROOT/'apply-material.py', ROOT/'material-update.json', ROOT/'tools/waybar_motion.py',
                     ROOT/'tools/waybar_motion.c', ROOT/'tools/material-lock.patch']
            paths.extend(ROOT/'config'/name for name in files)
            archive.writestr('Let-test/dots/hyprland/install-sddm.sh', 'exit "${SDDM_CHECK:-2}"')
            archive.writestr('Let-test/dots/hyprland/tools/build-material-lock.sh',
                             'echo updated > "$HOMELET_LOCK_DEST/hyprlock"')
            for path in paths:
                content = path.read_bytes()
                if path.name == 'settings.py':
                    content += b'\n# next release\n'
                archive.writestr('Let-test/dots/hyprland/' + str(path.relative_to(ROOT)), content)
        self.archive = data.getvalue()
        # Only stub executables are reachable in the real updater subprocess.
        commands = folder / 'bin'
        commands.mkdir()
        (commands/'bash').symlink_to('/usr/bin/bash')
        for name in ('hyprctl', 'systemctl', 'pgrep', 'makoctl', 'pkill', 'python3', 'pkexec'):
            command = commands / name
            command.write_text('''#!/bin/sh
echo "${0##*/} $*" >> "$LOG"
case "${0##*/} $*" in
    'pkexec '*) exit "${AUTH:-0}" ;;
    'hyprctl layers -j') echo '{}' ;;
    'hyprctl configerrors') if [ -f "$FAIL" ]; then echo 'invalid config'; fi ;;
    'pgrep '*"|"*) exit 1 ;;
    'pgrep '*)
        # Stock login services exist initially and after launch, not during stop.
        case "$*" in
            *waybar|*hypridle)
                if [ -f "$LOG.${4##*/}" ] && [ ! -f "$LOG.${4##*/}.stopped" ]; then
                    : > "$LOG.${4##*/}.stopped"; exit 1
                fi
                : > "$LOG.${4##*/}" ;;
        esac
        echo 2147483646 ;;
esac
exit 0
''')
            command.chmod(0o700)
        self.log = folder / 'commands'
        self.broken = folder / 'fail'
        env = patch.dict(os.environ, PATH=str(commands), HOME=str(folder), LOG=str(self.log), FAIL=str(self.broken),
                         HYPRLAND_INSTANCE_SIGNATURE='test', XDG_CONFIG_HOME=str(self.config))
        env.start()
        self.addCleanup(env.stop)

    def install(self, sddm=False):
        with patch.object(updates, 'fetch', side_effect=[b'{"tag_name":"1.1"}', self.archive]) as fetch:
            updates.install('1.1', self.config, self.state, sddm=sddm)
        self.assertTrue(fetch.call_args.args[0].endswith('/zipball/refs/tags/1.1'))

    def test_release_applies_and_restarts_the_desktop(self):
        self.stage()
        self.install()
        self.assertEqual(updates.current(self.config), '1.1')
        self.assertTrue(self.script.read_text().endswith('# next release\n'))
        self.assertEqual(self.secret.read_text(), 'personal')
        self.assertEqual(len(list((self.state/'material-backups').glob('*/manifest.json'))), 1)
        log = self.log.read_text()
        for command in ('hyprctl reload', 'hyprctl configerrors', 'makoctl reload', '--install-launcher',
                        'hl.exec_cmd("waybar")', 'hl.exec_cmd("hypridle")', 'try-restart hyprpolkitagent.service',
                        'widgets', 'workspaces', 'wallpaper', 'wl-paste --type text', 'wl-paste --type image'):
            self.assertIn(command, log)
        self.assertNotIn('hyprlock', log)
        self.assertNotIn('pkexec', log)

    def test_upgrades_local_lock_build_and_sddm(self):
        self.stage()
        receipt = self.config/updates.RECEIPT
        data = json.loads(receipt.read_text())
        data['lock_patch'] = 'old'
        receipt.write_text(json.dumps(data))
        binary = self.config.parent/'.local/lib/homelet/hyprlock'
        binary.parent.mkdir(parents=True)
        binary.write_text('original')
        binary.chmod(0o755)
        binary.with_name('lock-widgets-v1').touch()
        self.install(sddm=True)
        self.assertEqual(updates.current(self.config), '1.1')
        self.assertEqual(binary.read_text().strip(), 'updated')
        self.assertTrue(os.access(binary, os.X_OK))
        backup = next((self.state/'material-backups').glob('*/native/hyprlock'))
        self.assertEqual(backup.read_text(), 'original')
        self.assertIn('pkexec', self.log.read_text())

    def test_sddm_auth_is_last_and_cancellation_rolls_back(self):
        self.stage()
        original = self.script.read_bytes()
        with patch.dict(os.environ, AUTH='126'):
            with self.assertRaisesRegex(RuntimeError, 'SDDM authorization cancelled'):
                self.install(sddm=True)
        self.assertEqual(updates.current(self.config), '1.0')
        self.assertEqual(self.script.read_bytes(), original)
        log = self.log.read_text()
        self.assertLess(log.index('hyprctl configerrors'), log.index('pkexec'))
        self.assertEqual(log.count('pkexec'), 1)
        self.assertIn('install-sddm.sh', log)
        self.assertNotIn('restart sddm', log)

    def test_matching_sddm_theme_needs_no_privileges(self):
        self.stage()
        with patch.dict(os.environ, SDDM_CHECK='0'):
            self.install(sddm=True)
        self.assertNotIn('pkexec', self.log.read_text())
        self.assertEqual(updates.current(self.config), '1.1')

    def test_rejects_stale_click_and_personal_edits(self):
        self.stage()
        with patch.object(updates, 'fetch', return_value=b'{"tag_name":"1.2"}') as fetch:
            with self.assertRaisesRegex(RuntimeError, 'release changed'):
                updates.install('1.1', self.config, self.state)
            self.assertEqual(fetch.call_count, 1)
        self.script.write_text('# personal edit')
        with self.assertRaisesRegex(RuntimeError, 'Local changes'):
            self.install()
        self.assertEqual(updates.current(self.config), '1.0')
        self.assertEqual(self.script.read_text(), '# personal edit')
        self.assertNotIn('hyprctl reload', self.log.read_text())

    def test_reload_failure_rolls_back_version_and_files(self):
        self.stage()
        original = self.script.read_bytes()
        self.broken.touch()
        with self.assertRaisesRegex(RuntimeError, 'invalid config'):
            self.install()
        self.assertEqual(updates.current(self.config), '1.0')
        self.assertEqual(self.script.read_bytes(), original)
        self.assertEqual(self.log.read_text().count('hyprctl reload'), 2)


if __name__ == '__main__':
    unittest.main()
