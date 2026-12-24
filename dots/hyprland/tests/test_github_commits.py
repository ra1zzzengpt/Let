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


class CommitCacheTests(unittest.TestCase):
    def test_cache_reuse_and_offline_rows(self):
        import os
        import tempfile
        import json
        rows = [{'url':'https://github.com/a/b/commit/abc', 'title':'Test', 'repo':'a/b', 'sha':'abc', 'date':'2026-12-14'}]
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'XDG_CACHE_HOME':root}), patch.object(github_commits,'fetch',return_value=rows) as fetch:
            self.assertEqual(github_commits.load('Example'), (rows, False))
            self.assertEqual(github_commits.load('Example'), (rows, False))
            fetch.assert_called_once()
            cache=Path(root)/'homelet/github-commits/example.json'
            data=json.loads(cache.read_text());data['fetched']=0;cache.write_text(json.dumps(data))
            fetch.side_effect=OSError('offline')
            self.assertEqual(github_commits.load('Example'), (rows, True))


class BarCountTests(unittest.TestCase):
    def test_bar_payload_formats_and_caches_commit_count(self):
        import json, os, tempfile
        import github_bar
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'XDG_CACHE_HOME': root}):
            cfg = Path(root) / 'github.json'
            self.assertEqual(github_bar.bar_payload(cfg)['text'], '')
            cfg.write_text(json.dumps({'username': 'Example'}))
            with patch.object(github_bar, 'fetch_commit_count', return_value=412) as fetch:
                first = github_bar.bar_payload(cfg)
                second = github_bar.bar_payload(cfg)
            self.assertEqual(first['text'], '  412')
            self.assertEqual(second['text'], '  412')
            fetch.assert_called_once()
        self.assertEqual(github_bar.format_count(12450), '12.4k')
