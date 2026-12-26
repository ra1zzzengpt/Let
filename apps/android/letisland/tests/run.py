#!/usr/bin/env python3
"""Local JVM countdown, media inactivity, camera placement and palette tests, translated resource parity and APK checks."""
from pathlib import Path
import hashlib
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT/'app/src/main'


def main():
    with tempfile.TemporaryDirectory() as classes:
        for name in ('Countdown', 'CameraPlacement', 'Palette', 'MediaIdle'):
            subprocess.run(['javac', '-d', classes, APP/f'java/local/let/island/{name}.java',
                            ROOT/f'tests/{name}Test.java'], check=True, timeout=30)
            subprocess.run(['java', '-ea', '-cp', classes, f'local.let.island.{name}Test'], check=True, timeout=10)
    strings = lambda locale: {e.get('name') for e in ET.parse(APP/f'res/values{locale}/strings.xml').getroot()}
    assert strings('') == strings('-ru')
    ns = '{http://schemas.android.com/apk/res/android}'
    manifest = ET.parse(APP/'AndroidManifest.xml').getroot()
    assert not any(e.get(ns+'name') == 'android.permission.INTERNET' for e in manifest.findall('uses-permission'))
    assert all(s.get(ns+'exported') == 'false' for s in manifest.findall('application/service'))
    listener = manifest.find(f'application/service[@{ns}name=".Alerts"]')
    assert listener.get(ns+'permission') == 'android.permission.BIND_NOTIFICATION_LISTENER_SERVICE'
    filters = listener.find(f'meta-data[@{ns}name="android.service.notification.disabled_filter_types"]')
    assert set(filters.get(ns+'value').split('|')) == {'conversations', 'alerting', 'silent', 'ongoing'}
    apk = ROOT/'dist'/('Let-Island-'+manifest.get(ns+'versionName')+'.apk')
    assert (apk.parent/'SHA256SUMS').read_text().split() == [hashlib.sha256(apk.read_bytes()).hexdigest(), apk.name]
    with ZipFile(apk) as archive:
        assert not archive.testzip() and 'classes.dex' in archive.namelist()
    print('Let Island checks passed.')


if __name__ == '__main__':
    main()
