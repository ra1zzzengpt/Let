import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/material'))
import settings_search


class SettingsSearchTests(unittest.TestCase):
    def test_keywords_and_case(self):
        for query, page in [('обновить', 'about'), ('release', 'about'), ('SSH', 'server'), ('activity', 'activity'), ('отслеживание приложений', 'activity'), ('обои', 'appearance'), ('анимация', 'system'), ('свои приложения', 'dev'), ('workspace icons', 'waybar'), ('pixel updater', 'update'), ('пиксель', 'update'), ('pixel watch', 'update'), ('циферблат', 'update')]:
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

    def test_translator_keywords(self):
        self.assertEqual(settings_search.group_of('translator'), 'Services')
        self.assertEqual(settings_search.page_title('translator'), 'Translator')
        for query in ('перевод', 'переводчик', 'translate', 'translator', 'deepseek',
                      'google translate', 'ключ api', 'языки перевода', 'super+x'):
            with self.subTest(query=query):
                self.assertIn('translator', [row[0] for row in settings_search.search(query)])

    def test_group_metadata_and_lookup(self):
        self.assertEqual(set(settings_search.GROUPS), set(settings_search.GROUP_META))
        for group, pages in settings_search.GROUPS.items():
            self.assertTrue(group)
            icon, subtitle = settings_search.GROUP_META[group]
            self.assertTrue(icon and subtitle)
            for key, title, _, _ in pages:
                self.assertEqual(settings_search.group_of(key), group)
                self.assertEqual(settings_search.page_title(key), title)
        self.assertIsNone(settings_search.group_of('missing'))
        self.assertEqual(settings_search.page_title('missing'), '')
