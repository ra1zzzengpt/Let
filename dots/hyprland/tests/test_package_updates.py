import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import package_updates as updates


class PackageTest(unittest.TestCase):
    @patch.object(updates.shutil, 'which', side_effect=lambda name: name)
    @patch.object(updates.subprocess, 'run')
    def test_read_only_and_empty_vs_failure(self, run, which):
        run.return_value = Mock(returncode=0, stdout='kernel 1.1-2 -> 1.2-1\n')
        self.assertEqual(updates.check('Pacman'), ([('kernel','1.1-2','1.2-1')], ''))
        self.assertEqual(run.call_args.args[0], ['checkupdates','--nocolor'])
        run.return_value = Mock(returncode=2, stderr='offline')
        self.assertEqual(updates.check('Pacman'), ([], ''))
        self.assertIn('offline', updates.check('AUR')[1])
        self.assertEqual(run.call_args.args[0], ['paru','-Qua','--color','never'])

    @patch.object(updates.shutil, 'which', return_value=None)
    def test_missing_dependencies(self, which):
        self.assertIn('yay', updates.check('AUR')[1])
        self.assertIn('pacman-contrib', updates.check('Pacman')[1])


if __name__ == '__main__': unittest.main()
