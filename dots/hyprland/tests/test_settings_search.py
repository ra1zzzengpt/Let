import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/material'))
import settings_search


class SettingsSearchTests(unittest.TestCase):
    def test_keywords_and_case(self):
        for query, page in [('SSH', 'server'), ('обои', 'appearance'), ('анимация', 'system'), ('свои приложения', 'dev'), ('workspace icons', 'waybar')]:
            with self.subTest(query=query):
                self.assertIn(page, [row[0] for row in settings_search.search(query)])

    def test_no_results(self):
        self.assertEqual(settings_search.search(''), [])
        self.assertEqual(settings_search.search('does-not-exist'), [])
