"""Synthetic tests for the GTK-free translator backend."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib import error as urlerror
from urllib.parse import parse_qs, urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import translator


class FakeResponse:
    def __init__(self, payload):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload).encode('utf-8')
        self.payload = payload

    def read(self, size=-1):
        if size is None or size < 0:
            return self.payload
        return self.payload[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def deepseek_payload(content):
    return {
        'id': 'synthetic',
        'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': content}}],
    }


class TranslatorTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(os.environ, {'XDG_STATE_HOME': self.temp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.state = Path(self.temp.name) / 'homelet'

    def state_files(self):
        return sorted(path.name for path in self.state.iterdir()) if self.state.exists() else []


class LanguageAndPreferenceTests(TranslatorTestCase):
    def test_languages_contract(self):
        self.assertIsInstance(translator.LANGUAGES, dict)
        self.assertIn('ru', translator.LANGUAGES)
        self.assertIn('en', translator.LANGUAGES)
        self.assertNotIn('auto', translator.LANGUAGES)
        self.assertGreaterEqual(len(translator.LANGUAGES), 40)
        for code, name in translator.LANGUAGES.items():
            self.assertIsInstance(code, str)
            self.assertTrue(code)
            self.assertIsInstance(name, str)
            self.assertTrue(name)
        self.assertGreater(translator.MAX_CHARS, 500)

    def test_defaults_without_files(self):
        self.assertEqual(translator.load_preferences(), {
            'provider': 'google',
            'source': 'auto',
            'target': 'ru',
            'auto_translate': True,
        })

    def test_atomic_partial_preferences_update(self):
        translator.save_preferences()
        updated = translator.save_preferences(provider='deepseek', target='en')
        self.assertEqual(updated['provider'], 'deepseek')
        self.assertEqual(updated['target'], 'en')
        self.assertEqual(updated['source'], 'auto')
        self.assertTrue(updated['auto_translate'])
        updated = translator.save_preferences(auto_translate=False)
        self.assertEqual(translator.load_preferences(), {
            'provider': 'deepseek',
            'source': 'auto',
            'target': 'en',
            'auto_translate': False,
        })
        prefs = self.state / 'translator.json'
        self.assertEqual(stat.S_IMODE(prefs.stat().st_mode), 0o600)
        self.assertEqual(self.state_files(), ['translator.json'])
        saved = json.loads(prefs.read_text(encoding='utf-8'))
        self.assertEqual(set(saved), {'provider', 'source', 'target', 'auto_translate'})

    def test_invalid_preferences_are_rejected(self):
        translator.save_preferences(source='de')
        for kwargs in (
            {'provider': 'other'},
            {'source': 'auto2'},
            {'target': 'auto'},
            {'target': 'xx'},
            {'auto_translate': 'yes'},
            {'auto_translate': 1},
            {'unknown': True},
        ):
            with self.assertRaises(ValueError):
                translator.save_preferences(**kwargs)
        self.assertEqual(translator.load_preferences()['source'], 'de')
        dialect = translator.save_preferences(source='auto')
        self.assertEqual(dialect['source'], 'auto')

    def test_corrupt_preferences_fall_back_safely(self):
        self.state.mkdir(parents=True)
        prefs = self.state / 'translator.json'
        prefs.write_text('{not json', encoding='utf-8')
        self.assertEqual(translator.load_preferences()['provider'], 'google')
        prefs.write_text(json.dumps({
            'provider': 'bogus',
            'source': [],
            'target': {},
            'auto_translate': 'yes',
        }), encoding='utf-8')
        self.assertEqual(translator.load_preferences(), {
            'provider': 'google',
            'source': 'auto',
            'target': 'ru',
            'auto_translate': True,
        })
        prefs.write_text(json.dumps(['list']), encoding='utf-8')
        self.assertEqual(translator.load_preferences()['provider'], 'google')

    def test_api_key_storage_and_deletion(self):
        self.assertFalse(translator.has_api_key())
        translator.save_api_key('sk-synthetic-secret-123\n')
        self.assertTrue(translator.has_api_key())
        token = translator._token_path()
        self.assertEqual(token.read_text(encoding='utf-8').strip(), 'sk-synthetic-secret-123')
        self.assertEqual(stat.S_IMODE(token.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode) & 0o077, 0)
        self.assertEqual(self.state_files(), ['translator.token'])
        translator.delete_api_key()
        translator.delete_api_key()
        self.assertFalse(translator.has_api_key())
        self.assertFalse(token.exists())

    def test_invalid_api_keys_are_rejected(self):
        for value in ('', '   \n', 'sk bad', 'ключ', 'sk\nsecret', 'x' * 513, None, 123):
            with self.assertRaises(ValueError):
                translator.save_api_key(value)
        self.assertFalse(translator.has_api_key())

    def test_api_key_is_isolated_from_preferences_and_history(self):
        key = 'sk-isolated-secret-9f8e7d'
        translator.save_api_key(key)
        translator.save_preferences(provider='deepseek', target='en', auto_translate=False)
        self.assertEqual(self.state_files(), ['translator.json', 'translator.token'])
        self.assertNotIn(key, (self.state / 'translator.json').read_text(encoding='utf-8'))
        self.assertNotIn('translator.token', {
            'provider': 'deepseek', 'source': 'auto', 'target': 'en', 'auto_translate': False,
        })
        translator.delete_api_key()
        self.assertEqual(self.state_files(), ['translator.json'])


class ImageTests(TranslatorTestCase):
    def setUp(self):
        super().setUp()
        from PIL import Image
        data = io.BytesIO()
        Image.new('RGBA', (32, 16), (0, 0, 0, 0)).save(data, 'PNG')
        self.image = data.getvalue()

    def test_local_ocr_uses_pixels_on_stdin_and_selected_language(self):
        self.assertEqual(set(translator.OCR_LANGUAGES), {'auto', *translator.LANGUAGES})
        with patch.object(translator._request, 'urlopen') as network, \
             patch.object(subprocess, 'run') as run:
            run.return_value = subprocess.CompletedProcess([], 0, b'Hello\nworld\n')
            for source, code in [('auto', 'eng+rus'), ('ru', 'rus'), ('zh-CN', 'chi_sim')]:
                self.assertEqual(translator.recognize_image(self.image, source), 'Hello\nworld')
                args, kwargs = run.call_args
                self.assertEqual(args[0][:5], ['tesseract', 'stdin', 'stdout', '-l', code])
                self.assertTrue(kwargs['input'].startswith(b'P5\n'))
                self.assertGreater(kwargs['timeout'], 0)
                self.assertEqual(kwargs['stderr'], subprocess.DEVNULL)
            network.assert_not_called()
        self.assertEqual(self.state_files(), [])

    def test_bad_image_or_oversized_input_never_reaches_tesseract(self):
        with patch.object(subprocess, 'run') as run:
            with self.assertRaises(translator.TranslationError):
                translator.recognize_image(b'not an image', 'en')
            for limit in ('MAX_IMAGE_BYTES', 'MAX_IMAGE_PIXELS'):
                with patch.object(translator, limit, 10), self.assertRaisesRegex(translator.TranslationError, 'large'):
                    translator.recognize_image(self.image, 'en')
            run.assert_not_called()

    def test_ocr_errors_are_actionable_and_do_not_leak_input(self):
        cases = [
            (FileNotFoundError('private'), 'Install tesseract'),
            (subprocess.TimeoutExpired('private', 20), 'timed out'),
            (subprocess.CompletedProcess([], 1, b'private'), 'tesseract-data-rus'),
            (subprocess.CompletedProcess([], 0, b'  \n'), 'No text found'),
        ]
        for result, message in cases:
            with patch.object(subprocess, 'run', side_effect=[result]), \
                 self.assertRaisesRegex(translator.TranslationError, message) as caught:
                translator.recognize_image(self.image, 'ru')
            self.assertNotIn('private', str(caught.exception))


class GoogleTests(TranslatorTestCase):
    def test_google_translate_auto_multiline_without_key(self):
        response = FakeResponse([['Привет,', 'en'], ['мир!', 'en']])
        with patch.object(translator._request, 'urlopen', return_value=response) as post:
            result = translator.translate('Hello,\n\n  world!\r\n', 'auto', 'ru', 'google')
        self.assertEqual(result, ('Привет,\n\n  мир!\r\n', 'en'))
        post.assert_called_once()
        request = post.call_args.args[0]
        self.assertGreater(post.call_args.kwargs['timeout'], 0)
        self.assertTrue(request.full_url.startswith(translator.GOOGLE_ENDPOINT + '?'))
        query = parse_qs(urlsplit(request.full_url).query)
        self.assertEqual(query['client'], ['gtx'])
        self.assertEqual(query['sl'], ['auto'])
        self.assertEqual(query['tl'], ['ru'])
        self.assertNotIn('q', query)
        self.assertEqual(parse_qs(request.data.decode())['q'], ['Hello,', 'world!'])
        self.assertIsNone(request.get_header('Authorization'))

    def test_incomplete_batch_is_not_shown(self):
        with patch.object(translator._request, 'urlopen', return_value=FakeResponse(['один'])):
            with self.assertRaises(translator.TranslationError):
                translator.translate('one\ntwo', 'en', 'ru', 'google')

    def test_google_explicit_source_returns_no_detected_language(self):
        def fake_urlopen(request, timeout=None):
            self.assertIn('sl=de', request.full_url)
            return FakeResponse(['Hello'])
        with patch.object(translator._request, 'urlopen', side_effect=fake_urlopen):
            self.assertEqual(translator.translate('Hallo', 'de', 'en', 'google'), ('Hello', None))

    def test_google_detected_code_normalization(self):
        for raw, expected in (('zh', 'zh-CN'), ('zh-CN', 'zh-CN'), ('iw', 'he'), ('EN', 'en'), ('xx', None)):
            with patch.object(
                translator._request, 'urlopen',
                return_value=FakeResponse([['text', raw]]),
            ):
                self.assertEqual(translator.translate('text', 'auto', 'ru', 'google'), ('text', expected))

    def test_google_empty_text_and_limit(self):
        with patch.object(translator._request, 'urlopen', side_effect=AssertionError('network')):
            with self.assertRaises(translator.TranslationError):
                translator.translate(' \n\t ', 'auto', 'ru', 'google')
            with self.assertRaises(translator.TranslationError):
                translator.translate('a', 'auto', 'xx', 'google')
            with self.assertRaises(translator.TranslationError):
                translator.translate('a', 'xx', 'ru', 'google')
            with self.assertRaises(translator.TranslationError):
                translator.translate('a' * (translator.MAX_CHARS + 1), 'auto', 'ru', 'google')

    def test_google_same_language_short_circuits(self):
        with patch.object(translator._request, 'urlopen', side_effect=AssertionError('network')):
            self.assertEqual(translator.translate('same', 'en', 'en', 'google'), ('same', None))

    def test_google_http_errors_are_safe(self):
        cases = (
            (429, 'rate limit'),
            (400, 'rejected'),
            (403, 'rejected'),
            (500, 'unavailable'),
        )
        for code, phrase in cases:
            error = urlerror.HTTPError(
                translator.GOOGLE_ENDPOINT, code, 'raw secret body', None,
                io.BytesIO(b'raw response secret-text'),
            )
            with patch.object(translator._request, 'urlopen', side_effect=error):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('secret-text', 'auto', 'ru', 'google')
            message = str(caught.exception)
            self.assertIn(phrase, message.lower())
            self.assertNotIn('secret', message.lower())
            self.assertNotIn('raw response', message.lower())

    def test_google_network_and_malformed_responses(self):
        for error in (
            urlerror.URLError('secret host failure'),
            TimeoutError('secret timeout'),
            OSError('secret socket'),
        ):
            with patch.object(translator._request, 'urlopen', side_effect=error):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('text', 'auto', 'ru', 'google')
            self.assertIn('unreachable', str(caught.exception).lower())
            self.assertNotIn('secret', str(caught.exception).lower())

        for payload in (b'not json', b'{}', b'[null]', b'[[]]', b'[[1, 2]]'):
            with patch.object(translator._request, 'urlopen', return_value=FakeResponse(payload)):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('text', 'auto', 'ru', 'google')
            self.assertIn('unexpected', str(caught.exception).lower())

        for payload in (b'[["", "en"]]', b'[["  ", "en"]]'):
            with patch.object(translator._request, 'urlopen', return_value=FakeResponse(payload)):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('text', 'auto', 'ru', 'google')
            self.assertIn('empty', str(caught.exception).lower())

    def test_google_oversized_response_is_rejected(self):
        with patch.object(translator, 'MAX_RESPONSE_BYTES', 16):
            with patch.object(
                translator._request, 'urlopen',
                return_value=FakeResponse(b'x' * 64),
            ):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('text', 'auto', 'ru', 'google')
        self.assertIn('unexpected', str(caught.exception).lower())


class DeepSeekTests(TranslatorTestCase):
    def save_key(self, key='sk-deepseek-secret-42'):
        translator.save_api_key(key)

    def test_missing_key_never_falls_back_to_google(self):
        with patch.object(
            translator._request, 'urlopen',
            side_effect=AssertionError('no network allowed without key'),
        ) as mocked:
            with self.assertRaises(translator.TranslationError) as caught:
                translator.translate('hello', 'auto', 'ru', 'deepseek')
        mocked.assert_not_called()
        self.assertIn('key', str(caught.exception).lower())

    def test_deepseek_explicit_source_request_and_plain_result(self):
        self.save_key()
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured['request'] = request
            captured['timeout'] = timeout
            return FakeResponse(deepseek_payload('Привет\nмир'))

        text = 'Hello\nworld'
        with patch.object(translator._request, 'urlopen', side_effect=fake_urlopen):
            result = translator.translate(text, 'en', 'ru', 'deepseek')
        self.assertEqual(result, ('Привет\nмир', None))
        request = captured['request']
        self.assertEqual(request.full_url, translator.DEEPSEEK_ENDPOINT)
        self.assertTrue(request.full_url.startswith('https://'))
        self.assertEqual(request.get_header('Authorization'), 'Bearer sk-deepseek-secret-42')
        body = json.loads(request.data.decode('utf-8'))
        self.assertEqual(body['model'], 'deepseek-flash')
        self.assertEqual(body['thinking'], {'type': 'disabled'})
        self.assertNotIn('Authorization', request.headers)
        self.assertFalse(body['stream'])
        self.assertEqual(body['messages'][0]['role'], 'system')
        self.assertIn('English', body['messages'][0]['content'])
        self.assertIn('Russian', body['messages'][0]['content'])
        self.assertEqual(body['messages'][1]['content'], text)
        self.assertNotIn('response_format', body)
        self.assertNotIn('sk-deepseek-secret-42', request.data.decode('utf-8'))
        self.assertGreater(captured['timeout'], 0)

    def test_deepseek_auto_uses_json_detection(self):
        self.save_key()
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured['body'] = json.loads(request.data.decode('utf-8'))
            content = json.dumps({'detected_language': 'en', 'translation': 'Привет'})
            return FakeResponse(deepseek_payload(content))

        with patch.object(translator._request, 'urlopen', side_effect=fake_urlopen):
            self.assertEqual(
                translator.translate('Hello', 'auto', 'ru', 'deepseek'),
                ('Привет', 'en'),
            )
        self.assertEqual(captured['body'].get('response_format'), {'type': 'json_object'})
        self.assertIn('JSON', captured['body']['messages'][0]['content'])

    def test_deepseek_auto_unknown_detected_code_is_none(self):
        self.save_key()
        content = json.dumps({'detected_language': 'xx', 'translation': 'Привет'})
        with patch.object(
            translator._request, 'urlopen',
            return_value=FakeResponse(deepseek_payload(content)),
        ):
            self.assertEqual(
                translator.translate('Hello', 'auto', 'ru', 'deepseek'),
                ('Привет', None),
            )

    def test_deepseek_http_errors_are_safe_and_do_not_include_key(self):
        key = 'sk-deepseek-secret-42'
        self.save_key(key)
        cases = (
            (401, 'invalid'),
            (403, 'invalid'),
            (402, 'balance'),
            (429, 'rate limit'),
            (400, 'rejected'),
            (503, 'unavailable'),
        )
        for code, phrase in cases:
            error = urlerror.HTTPError(
                translator.DEEPSEEK_ENDPOINT, code, 'raw secret body', None,
                io.BytesIO(b'raw key echo secret-text'),
            )
            with patch.object(translator._request, 'urlopen', side_effect=error):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('secret-text', 'en', 'ru', 'deepseek')
            message = str(caught.exception)
            self.assertIn(phrase, message.lower())
            self.assertNotIn('secret', message.lower())
            self.assertNotIn(key, message)

    def test_deepseek_network_and_malformed_responses_are_safe(self):
        self.save_key()
        for error in (
            urlerror.URLError('secret failure'),
            TimeoutError('secret timeout'),
        ):
            with patch.object(translator._request, 'urlopen', side_effect=error):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('secret-text', 'en', 'ru', 'deepseek')
            self.assertIn('unreachable', str(caught.exception).lower())
            self.assertNotIn('secret', str(caught.exception).lower())

        bad_contents = (
            None, '', '   ', json.dumps({'detected_language': 'en'}),
            json.dumps(['not', 'object']), 'not json',
        )
        for content in bad_contents:
            with patch.object(
                translator._request, 'urlopen',
                return_value=FakeResponse(deepseek_payload(content)),
            ):
                with self.assertRaises(translator.TranslationError) as caught:
                    translator.translate('Hello', 'auto', 'ru', 'deepseek')
            self.assertIn('unexpected', str(caught.exception).lower())
            self.assertNotIn('secret', str(caught.exception).lower())

        for payload in (b'not json', b'{}', b'{"choices":[]}'):
            with patch.object(
                translator._request, 'urlopen',
                return_value=FakeResponse(payload),
            ):
                with self.assertRaises(translator.TranslationError):
                    translator.translate('Hello', 'en', 'ru', 'deepseek')

    def test_non_automatic_provider_routing_and_console_output(self):
        self.save_key()
        seen = []

        def fake_urlopen(request, timeout=None):
            seen.append(request.full_url)
            return FakeResponse(deepseek_payload('ok'))

        out, err = io.StringIO(), io.StringIO()
        with patch.object(translator._request, 'urlopen', side_effect=fake_urlopen):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(translator.translate('secret-text', 'en', 'ru', 'deepseek'), ('ok', None))
        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0].startswith('https://api.deepseek.com/'))
        self.assertEqual(out.getvalue() + err.getvalue(), '')
        self.assertEqual(self.state_files(), ['translator.token'])

    def test_provider_selection_from_preferences(self):
        translator.save_preferences(provider='deepseek')
        with patch.object(
            translator._request, 'urlopen',
            side_effect=AssertionError('deepseek has no key'),
        ):
            with self.assertRaises(translator.TranslationError) as caught:
                translator.translate('hello', 'en', 'ru')
        self.assertIn('key', str(caught.exception).lower())

        translator.save_preferences(provider='google')
        with patch.object(
            translator._request, 'urlopen',
            return_value=FakeResponse([['привет', 'en']]),
        ):
            self.assertEqual(translator.translate('hello', 'auto', 'ru'), ('привет', 'en'))

    def test_failed_google_does_not_call_deepseek(self):
        self.save_key()
        error = urlerror.HTTPError(
            translator.GOOGLE_ENDPOINT, 429, 'limit', None, io.BytesIO(b''),
        )
        with patch.object(translator._request, 'urlopen', side_effect=error) as mocked:
            with self.assertRaises(translator.TranslationError):
                translator.translate('hello', 'auto', 'ru', 'google')
        self.assertEqual(mocked.call_count, 1)


if __name__ == '__main__':
    unittest.main()
