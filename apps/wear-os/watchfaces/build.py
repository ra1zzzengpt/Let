#!/usr/bin/env python3
"""Build the Let Bubble Arcs Wear OS APK using the repository's Android SDK helper."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('android_tools', ROOT.parents[1]/'android/letwidgets/build.py')
sdk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdk)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--offline', action='store_true')
    p.add_argument('--validator', type=Path, help='Official Google wff-validator.jar')
    p.add_argument('--variant', choices=['arcs', 'bubble'], help=argparse.SUPPRESS)  # Older build commands
    args = p.parse_args()
    app = ROOT/'bubble/src/main'
    home = sdk.java_home()
    android, bt = sdk.tools(args.offline)
    run = sdk.run
    if args.validator:
        run([home/'bin/java', '-jar', args.validator, '1', app/'res/raw/watchface.xml'])
    build = ROOT/'build/arcs'; build.mkdir(parents=True,exist_ok=True)
    dist = ROOT/'dist'; dist.mkdir(exist_ok=True)
    run([bt/'aapt2','compile','--dir',app/'res','-o',build/'resources.zip'])
    manifest = app/'AndroidManifest.xml'
    run([bt/'aapt2','link','-o',build/'unsigned.apk','--manifest',manifest,
         '-I',android,build/'resources.zip'])
    run([bt/'zipalign','-f','4',build/'unsigned.apk',build/'aligned.apk'])
    signing = ROOT/'signing/arcs'
    key, password = signing/'release.p12', signing/'password.txt'
    if not key.is_file() or not password.is_file():
        raise RuntimeError('Restore the original signing/arcs/ directory before updating Bubble Arcs.')
    version = ET.parse(manifest).getroot().get('{http://schemas.android.com/apk/res/android}versionName')
    apk = dist/f'Let-Bubble-Arcs-{version}.apk'
    signer=[home/'bin/java','-jar',bt/'lib/apksigner.jar']
    run([*signer,'sign','--ks',key,'--ks-key-alias','homelet','--ks-pass','file:'+str(password),'--out',apk,build/'aligned.apk'])
    run([*signer,'verify','--verbose',apk])
    run([bt/'zipalign','-c','4',apk])
    with ZipFile(apk) as z:
        assert z.testzip() is None
        assert not any(n.endswith('.dex') for n in z.namelist()), 'WFF must be resource-only'
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    (dist/'SHA256SUMS').write_text(f'{digest}  {apk.name}\n')
    print(apk)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Build failed: {error}') from None
