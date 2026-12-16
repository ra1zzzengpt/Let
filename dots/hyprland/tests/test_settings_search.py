import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/material'))
import settings_search


class SettingsSearchTests(unittest.TestCase):
    def test_keywords_and_case(self):
        for query, page in [('обновить', 'about'), ('release', 'about'), ('SSH', 'server'), ('activity', 'activity'), ('отслеживание приложений', 'activity'), ('обои', 'appearance'), ('анимация', 'system'), ('свои приложения', 'dev'), ('workspace icons', 'waybar')]:
            with self.subTest(query=query):
                self.assertIn(page, [row[0] for row in settings_search.search(query)])

    def test_separate_sound_input_and_lock_destinations(self):
        for query, key in [('звук кнопок', 'system'), ('typing volume', 'system'), ('раскладка', 'input'),
                           ('touchpad', 'input'), ('idle lock', 'lockscreen'), ('горячие клавиши', 'keybinds')]:
            with self.subTest(query=query):
                self.assertEqual(settings_search.search(query)[0][0], key)

    def test_no_results(self):
        self.assertEqual(settings_search.search(''), [])
        self.assertEqual(settings_search.search('does-not-exist'), [])
