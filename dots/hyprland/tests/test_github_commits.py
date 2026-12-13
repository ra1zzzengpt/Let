import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import github_commits


class CommitsTests(unittest.TestCase):
    def test_public_commit_and_multiline_title(self):
        rows = github_commits.normalize({'items': [{'html_url': 'https://github.com/a/b/commit/abc123', 'sha': 'abc123456', 'commit': {'message': 'Fix issue\n\nDetails', 'committer': {'date': '2026-12-13T10:00:00Z'}}, 'repository': {'full_name': 'a/b'}}]})
        self.assertEqual(rows[0]['title'], 'Fix issue')
        self.assertEqual(rows[0]['sha'], 'abc1234')
        self.assertEqual(rows[0]['date'], '2026-12-13')

    def test_external_links_are_ignored(self):
        self.assertEqual(github_commits.normalize({'items': [{'html_url': 'https://evil.test/commit/a'}]}), [])

    def test_invalid_user_never_requests(self):
        with patch.object(github_commits, 'urlopen') as request:
            with self.assertRaises(ValueError):
                github_commits.fetch('user other-filter')
            request.assert_not_called()
