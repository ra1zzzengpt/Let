import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MATERIAL = ROOT / 'config/hypr/material'
WAYBAR = ROOT / 'config/waybar'
for folder in (MATERIAL, WAYBAR):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


class TranslatorSettingsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = self.root / 'config'
        self.state = self.root / 'state'
        self.config.mkdir()
        self.state.mkdir()
        env = patch.dict(os.environ, {
            'XDG_STATE_HOME': str(self.state),
            'XDG_CONFIG_HOME': str(self.config),
        })
        env.start()
        self.addCleanup(env.stop)
        sys.modules.pop('translator', None)
        import translator
        self.translator = translator

    def make_app(self):
        import settings
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            self.skipTest('No GTK display')
        app = settings.Settings()
        app.colors = settings.palettes.PALETTES['mono']
        app.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        app.status = Gtk.Label()
        app.page = 'translator'
        app.page_scroll = Gtk.Adjustment()
        app.navigation = {}
        app.group_widgets = {}
        app.expanded_groups = set()
        app.search_active = False
        app.layout_stamp = lambda: ()
        window = Gtk.OffscreenWindow()
        self.addCleanup(window.destroy)
        window.add(app.content)
        self.addCleanup(app.content.destroy)
        window.show_all()
        return app, settings, Gtk

    def install_work(self, app):
        def work(task, message, done=None, failed=None):
            try:
                result = task()
            except Exception as error:
                app.status.set_text('Could not apply: ' + str(error))
                if failed:
                    failed(str(error))
                else:
                    app.show_page(app.page)
                return
            app.status.set_text(message)
            if done:
                done(result)
            else:
                app.show_page(app.page)
        app.work = work

    def descendants(self, widget, Gtk):
        yield widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                yield from self.descendants(child, Gtk)

    def find(self, app, Gtk, kind, **attrs):
        for widget in self.descendants(app.content, Gtk):
            if not isinstance(widget, kind):
                continue
            if all(getattr(widget, name)() == value for name, value in attrs.items()):
                return widget
        self.fail(f'Control not found: {kind.__name__} {attrs}')

    def key_entry(self, app, Gtk):
        return self.find(app, Gtk, Gtk.Entry,
                         get_placeholder_text='Paste a new DeepSeek API key')

    def buttons(self, app, Gtk):
        return {widget.get_label(): widget for widget in self.descendants(app.content, Gtk)
                if isinstance(widget, Gtk.Button) and widget.get_label()}

    def visible_text(self, app, Gtk):
        chunks = []
        for widget in self.descendants(app.content, Gtk):
            if isinstance(widget, Gtk.Label):
                chunks.append(widget.get_text())
            elif isinstance(widget, Gtk.Entry):
                chunks.append(widget.get_text())
        chunks.append(app.status.get_text())
        return '\n'.join(chunks)

    def test_page_has_controls_icon_search_and_notices(self):
        app, settings, Gtk = self.make_app()
        with patch.object(settings.typing_sound, 'play'):
            app.show_page('translator')
        combo = self.find(app, Gtk, Gtk.ComboBoxText)
        self.assertEqual(combo.get_active_id(), 'google')
        switch = self.find(app, Gtk, Gtk.Switch)
        self.assertTrue(switch.get_active())
        entry = self.key_entry(app, Gtk)
        self.assertFalse(entry.get_visibility())
        self.assertEqual(entry.get_text(), '')
        buttons = self.buttons(app, Gtk)
        self.assertIn('Save translator settings', buttons)
        self.assertIn('Delete saved key', buttons)
        self.assertFalse(buttons['Delete saved key'].get_sensitive())
        text = self.visible_text(app, Gtk)
        self.assertIn('Super+X', text)
        self.assertIn('Ctrl + Enter', text)
        self.assertIn('Google Translate', text)
        self.assertIn('DeepSeek', text)
        lowered = text.casefold()
        self.assertIn('sent to the selected online service', lowered)
        self.assertIn('pricing', lowered)
        self.assertIn('billed', lowered)
        import cairo
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32)
        settings.draw_vector_icon(cairo.Context(surface), 'translator', 22, '#ffffff', '#111111')
        self.assertIn('translator', [row[0] for row in settings.settings_search.search('перевод')])

    def test_save_key_preferences_delete_without_leaking_secret(self):
        app, settings, Gtk = self.make_app()
        self.install_work(app)
        secret = 'sk-unit-secret-0123456789'
        with patch.object(settings.typing_sound, 'play'), \
             patch.object(settings.subprocess, 'Popen') as popen, \
             patch.object(settings.subprocess, 'run') as run:
            app.show_page('translator')
            combo = self.find(app, Gtk, Gtk.ComboBoxText)
            combo.set_active_id('deepseek')
            switch = self.find(app, Gtk, Gtk.Switch)
            switch.set_active(False)
            entry = self.key_entry(app, Gtk)
            entry.set_text(secret)
            self.buttons(app, Gtk)['Save translator settings'].clicked()

            prefs = self.translator.load_preferences()
            self.assertEqual(prefs, {
                'provider': 'deepseek', 'source': 'auto', 'target': 'ru', 'auto_translate': False,
            })
            self.assertTrue(self.translator.has_api_key())
            token = self.state / 'homelet' / 'translator.token'
            self.assertTrue(token.is_file())
            self.assertEqual(token.stat().st_mode & 0o777, 0o600)
            self.assertEqual(token.read_text().strip(), secret)
            popen.assert_not_called()
            run.assert_not_called()
            text = self.visible_text(app, Gtk)
            self.assertNotIn(secret, text)
            self.assertIn('saved', text.casefold())
            self.assertIn('never displayed', text.casefold())
            self.assertEqual(self.key_entry(app, Gtk).get_text(), '')
            self.assertFalse(self.key_entry(app, Gtk).get_visibility())
            self.assertTrue(self.buttons(app, Gtk)['Delete saved key'].get_sensitive())

            self.buttons(app, Gtk)['Delete saved key'].clicked()
            self.assertFalse(self.translator.has_api_key())
            self.assertFalse(token.exists())
            self.assertEqual(self.translator.load_preferences()['provider'], 'google')
            self.assertNotIn(secret, self.visible_text(app, Gtk))
            self.assertFalse(self.buttons(app, Gtk)['Delete saved key'].get_sensitive())
            self.assertIn('No API key saved', self.visible_text(app, Gtk))

    def test_deepseek_requires_key_and_reports_safe_error(self):
        app, settings, Gtk = self.make_app()
        self.install_work(app)
        with patch.object(settings.typing_sound, 'play'):
            app.show_page('translator')
            self.find(app, Gtk, Gtk.ComboBoxText).set_active_id('deepseek')
            self.buttons(app, Gtk)['Save translator settings'].clicked()
        self.assertIn('DeepSeek API key', app.status.get_text())
        self.assertEqual(self.translator.load_preferences()['provider'], 'google')
        self.assertFalse(self.translator.has_api_key())
        self.assertFalse((self.state / 'homelet' / 'translator.token').exists())
        self.assertEqual(self.find(app, Gtk, Gtk.ComboBoxText).get_active_id(), 'google')

    def test_invalid_key_is_rejected_without_leaking(self):
        app, settings, Gtk = self.make_app()
        self.install_work(app)
        bad = 'sk-bad key with spaces'
        with patch.object(settings.typing_sound, 'play'):
            app.show_page('translator')
            self.key_entry(app, Gtk).set_text(bad)
            self.buttons(app, Gtk)['Save translator settings'].clicked()
        self.assertIn('Invalid API key', app.status.get_text())
        self.assertNotIn(bad, self.visible_text(app, Gtk))
        self.assertFalse(self.translator.has_api_key())

    def test_ai_chat_shares_the_key_but_not_the_translation_provider(self):
        app, settings, Gtk = self.make_app()
        self.install_work(app)
        self.translator.save_preferences(target='ja', auto_translate=False)
        before = self.translator.load_preferences()
        with patch.object(settings.typing_sound, 'play'):
            app.show_page('ai')
            entry = self.key_entry(app, Gtk)
            self.assertFalse(entry.get_visibility())
            self.assertIn('Super+Z', self.visible_text(app, Gtk))
            entry.set_text('sk-synthetic-chat')
            self.buttons(app, Gtk)['Save API key'].clicked()
            self.assertTrue(self.translator.has_api_key())
            self.assertEqual(self.translator.load_preferences(), before)
            self.assertNotIn('sk-synthetic-chat', self.visible_text(app, Gtk))
            self.assertEqual(self.key_entry(app, Gtk).get_text(), '')
            self.translator.save_preferences(provider='deepseek')
            self.buttons(app, Gtk)['Delete saved key'].clicked()
            self.assertFalse(self.translator.has_api_key())
            self.assertEqual(self.translator.load_preferences(), before)
        for keyword in ('чат', 'super+z', 'deepseek flash'):
            self.assertIn('ai', [result[0] for result in settings.settings_search.search(keyword)])

    def test_backup_archive_excludes_translator_token(self):
        import desktop_backup
        config = self.root / 'backup-config'
        (config / 'waybar').mkdir(parents=True)
        (config / 'waybar/config.jsonc').write_text('{}')
        state = self.state / 'homelet'
        self.translator.save_preferences(provider='deepseek')
        secret = 'sk-backup-secret-9876543210'
        self.translator.save_api_key(secret)
        self.assertTrue((state / 'translator.token').is_file())
        archive_path = desktop_backup.create(config, state)
        from zipfile import ZipFile
        with ZipFile(archive_path) as archive:
            names = archive.namelist()
            self.assertNotIn('state/homelet/translator.token', names)
            for name in names:
                self.assertNotIn(secret.encode(), archive.read(name))
                self.assertNotIn(b'translator.token', archive.read(name))

    def test_cli_page_flag_opens_translator(self):
        script = str(MATERIAL / 'settings.py')
        code = (
            'import gi, os, runpy, sys\n'
            'gi.require_version("Gtk", "3.0")\n'
            'from gi.repository import Gtk\n'
            'script, page = sys.argv[1], sys.argv[2]\n'
            'sys.path.insert(0, os.path.dirname(script))\n'
            'captured = {}\n'
            'def fake_run(self, argv):\n'
            '    captured["page"] = self.page\n'
            '    return 0\n'
            'Gtk.Application.run = fake_run\n'
            'sys.argv = [script, "--page", page]\n'
            'try:\n'
            '    runpy.run_path(script, run_name="__main__")\n'
            'except SystemExit:\n'
            '    pass\n'
            'print("PAGE=" + str(captured.get("page")))\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env['XDG_STATE_HOME'] = str(Path(tmp) / 'state')
            env['XDG_CONFIG_HOME'] = str(Path(tmp) / 'config')
            result = subprocess.run(
                [sys.executable, '-c', code, script, 'translator'],
                env=env, capture_output=True, text=True, timeout=60,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('PAGE=translator', result.stdout)

    def test_search_group_and_metadata(self):
        import settings_search
        self.assertEqual(settings_search.group_of('translator'), 'Services')
        self.assertEqual(settings_search.page_title('translator'), 'Translator')
        for query in ('перевод', 'переводчик', 'translate', 'deepseek', 'super+x'):
            with self.subTest(query=query):
                self.assertIn('translator', [item[0] for item in settings_search.search(query)])


if __name__ == '__main__':
    unittest.main()
