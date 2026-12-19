#!/usr/bin/env python3
"""Offline tests: no network requests, real keys or GitHub mutations."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

release = module('release', 'release.py')
builder = module('builder', 'build.py')

class ReleaseTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(release.metadata('v4.4.0', '1'), ('4.4.0', 1001))
        for tag in ('release/4.4', 'v4.4-rc.1', '$(false)', 'релиз', 'x'*200, '+test'):
            name, code = release.metadata(tag, '17')
            builder.validate_version(name, code)
            self.assertNotIn('/', name)
        self.assertNotEqual(release.metadata('a/b',1)[0],release.metadata('a-b',1)[0])
        with self.assertRaises(ValueError): release.metadata('v1',0)
        with self.assertRaises(ValueError): builder.validate_version('../escape',10)
        with self.assertRaises(ValueError): builder.validate_version('v1',2100000001)

    def test_missing_key_fails_before_build(self):
        with tempfile.TemporaryDirectory() as temp:
            argv=['build.py','--standalone','--require-signing-key','--signing-dir',temp]
            with patch('sys.argv',argv), patch.object(builder,'tools') as tools:
                with self.assertRaisesRegex(RuntimeError,'signing material is missing'): builder.main()
                tools.assert_not_called()
            self.assertEqual(list(Path(temp).iterdir()),[])

    def test_prepare_and_cleanup(self):
        with tempfile.TemporaryDirectory() as temp:
            env={'RUNNER_TEMP':temp,'GITHUB_REF_NAME':'v4.4','GITHUB_RUN_NUMBER':'2','GITHUB_OUTPUT':temp+'/output',
                 'DEVWIDGETS_KEYSTORE_BASE64':base64.b64encode(b'fake-test-key').decode(),'DEVWIDGETS_KEYSTORE_PASSWORD':'test-password'}
            with patch.dict(os.environ,env):
                release.prepare()
                key=Path(temp)/'devwidgets-signing/release.p12'
                self.assertEqual(key.read_bytes(),b'fake-test-key')
                self.assertEqual(key.stat().st_mode & 0o777,0o600)
                self.assertEqual(Path(env['GITHUB_OUTPUT']).read_text(),'version=4.4\ncode=1002\n')
                release.cleanup();self.assertFalse(key.parent.exists())
                release.cleanup() # always() is safe even if prepare failed
            with patch.dict(os.environ,{**env,'DEVWIDGETS_KEYSTORE_BASE64':''}):
                with self.assertRaisesRegex(ValueError,'repository secrets'):release.prepare()
            with patch.dict(os.environ,{**env,'DEVWIDGETS_KEYSTORE_BASE64':'invalid!'}):
                with self.assertRaisesRegex(ValueError,'valid base64'):release.prepare()

    def assets(self, folder):
        folder.mkdir()
        lines=[]
        for name in ('DevWidgets-4.4-standalone.apk','DevWidgets-source.zip'):
            p=folder/name;p.write_bytes(b'fixture');lines.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+name+'\n')
        (folder/'SHA256SUMS').write_text(''.join(lines))

    def test_current_and_legacy_assets(self):
        for brand in ('Let', 'Homelet', 'DevWidgets'):
            with self.subTest(brand=brand), tempfile.TemporaryDirectory() as temp:
                folder=Path(temp);lines=[]
                for name in (f'{brand}-4.7-standalone.apk',f'{brand}-source.zip'):
                    path=folder/name;path.write_bytes(b'release fixture')
                    lines.append(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+name+'\n')
                (folder/'SHA256SUMS').write_text(''.join(lines))
                self.assertEqual(len(release.release_assets(folder)),3)

    def test_letwidgets_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);lines=[]
            for name in ('LetWidgets-4.8-standalone.apk','LetWidgets-source.zip'):
                path=folder/name;path.write_bytes(b'letwidgets fixture')
                lines.append(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+name+'\n')
            (folder/'SHA256SUMS').write_text(''.join(lines))
            self.assertEqual(len(release.release_assets(folder)),3)

    def test_assets_reject_damage_and_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/'assets';self.assets(folder)
            self.assertEqual(len(release.release_assets(folder)),3)
            (folder/'DevWidgets-4.4-standalone.apk').write_bytes(b'damaged')
            with self.assertRaisesRegex(ValueError,'checksum'):release.release_assets(folder)
            (folder/'SHA256SUMS').write_text('abc  ../secret.apk\n')
            with self.assertRaisesRegex(ValueError,'asset name'):release.release_assets(folder)

    def test_draft_then_upload_then_publish_and_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assets(Path(temp)/'devwidgets-release')
            env={'RUNNER_TEMP':temp,'GITHUB_REF_NAME':'v4.4','GITHUB_REPOSITORY':'owner/repo'}
            calls=[]
            def fake(args, **kwargs):
                calls.append(args)
                if 'view' in args:return subprocess.CompletedProcess(args,1,'','not found')
                if args[:2]==['git','describe']:return subprocess.CompletedProcess(args,0,'v4.3\n','')
                if args[:2]==['git','log']:return subprocess.CompletedProcess(args,0,'- Change (abc123)\n','')
                return subprocess.CompletedProcess(args,0,'','')
            with patch.dict(os.environ,env),patch.object(release.subprocess,'run',side_effect=fake):release.publish()
            operations=[c[2] for c in calls if c[:2]==['gh','release']]
            self.assertEqual(operations,['view','create','upload','edit'])
            create=next(c for c in calls if 'create' in c)
            self.assertIn('--draft',create);self.assertIn('--generate-notes',create);self.assertIn('--verify-tag',create)
            calls.clear()
            def failing(args,**kwargs):
                if 'upload' in args:raise subprocess.CalledProcessError(1,args)
                return fake(args,**kwargs)
            with patch.dict(os.environ,env),patch.object(release.subprocess,'run',side_effect=failing):
                with self.assertRaises(subprocess.CalledProcessError):release.publish()
            self.assertFalse(any('edit' in c for c in calls))

    def test_public_release_is_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assets(Path(temp)/'devwidgets-release')
            with patch.dict(os.environ,{'RUNNER_TEMP':temp,'GITHUB_REF_NAME':'v1','GITHUB_REPOSITORY':'o/r'}), patch.object(release.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps({'isDraft':False}),'')) as call:
                release.publish();self.assertEqual(call.call_count,1)

if __name__ == '__main__':
    unittest.main()
