import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import desktop_backup as b


class BackupTest(unittest.TestCase):
    def test_release_links_secrets_and_atomic_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config, state, release = root/'config', root/'state', root/'release'
            for path in (config, state, release): path.mkdir()
            (config/'waybar').symlink_to(release)
            (release/'agent.token').write_text('do not include')
            (release/'style.css').symlink_to(release/'agent.token')
            (state/'settings.json').write_text('private')
            with self.assertRaises(ValueError): b.create(config, state)
            self.assertFalse(list(b.folder(state).iterdir()))
            (release/'config.jsonc').write_text('{}')
            (state/'widgets.json').write_text('layout')
            path = b.create(config, state)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with ZipFile(path) as archive:
                self.assertEqual(archive.namelist(), ['config/waybar/config.jsonc', 'state/homelet/widgets.json'])
                self.assertEqual(archive.read('state/homelet/widgets.json'), b'layout')
            self.assertEqual(b.snapshots(state), [path])


if __name__ == '__main__': unittest.main()
