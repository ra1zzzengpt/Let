"""Run the real installer in a private user namespace with temporary targets."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LoginThemeTest(unittest.TestCase):
    def test_password_feedback(self):
        runner = shutil.which('qmltestrunner-qt6') or '/usr/lib/qt6/bin/qmltestrunner'
        if not Path(runner).is_file():
            self.skipTest('Qt Quick Test is unavailable')
        result = subprocess.run([runner, '-input', str(ROOT/'tests/tst_password.qml')],
                                env=dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software'),
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_check_install_and_restore_after_failure(self):
        if not shutil.which('unshare') or subprocess.run(['unshare', '-Ur', 'true'], capture_output=True).returncode:
            self.skipTest('User namespaces unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            theme = root/'themes/let'
            conf = root/'etc/let.conf'
            backups = root/'backups'
            (root/'config').symlink_to(ROOT/'config')
            installer = root/'install-sddm.sh'
            source = (ROOT/'install-sddm.sh').read_text()
            source = source.replace('theme=/usr/share/sddm/themes/minimal-hyprland', f'theme={theme}')
            source = source.replace('conf=/etc/sddm.conf.d/99-minimal-hyprland.conf', f'conf={conf}')
            source = source.replace('backup_root=/var/lib/homelet/sddm-backups', f'backup_root={backups}')
            installer.write_text(source)

            def run(*args, expected=0):
                result = subprocess.run(['unshare', '-Ur', 'bash', str(installer), *args],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, expected, result.stderr)

            run('--check', expected=2)
            self.assertFalse(theme.exists())
            run()
            run('--check')
            self.assertIn('Current=minimal-hyprland', conf.read_text())
            self.assertTrue(os.access(theme/'Xsetup', os.X_OK))
            self.assertTrue((theme/'homelet_bubble.ttf').is_file())
            self.assertTrue((theme/'PasswordFeedback.qml').is_file())
            (theme/'PasswordFeedback.qml').unlink()
            run('--check', expected=2)
            run()
            (theme/'Main.qml').write_text('previous')
            run('--check', expected=2)
            installer.write_text(source.replace('mv -fT -- "$new_conf" "$conf"', 'false'))
            run(expected=1)
            self.assertEqual((theme/'Main.qml').read_text(), 'previous')
            installer.write_text(source)
            run()
            run('--check')
            self.assertTrue(any(f.read_text() == 'previous' for f in backups.glob('*/theme/Main.qml')))
            conf.write_text('personal')
            run(expected=1)
            self.assertEqual(conf.read_text(), 'personal')


if __name__ == '__main__':
    unittest.main()
