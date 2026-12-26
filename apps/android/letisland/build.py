#!/usr/bin/env python3
"""Compile and sign Let Island using the existing Android SDK helper."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import secrets
import shutil
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
APP = ROOT/'app/src/main'
BUILD = ROOT/'build'
spec = importlib.util.spec_from_file_location('android_tools', ROOT.parent/'letwidgets/build.py')
sdk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdk)
sdk.ROOT = ROOT
sdk.SDK = ROOT/'.toolchain/android-sdk'
sdk.PLATFORM = 'android-36'
sdk.TOOLS_VERSION = '36.0.0'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--local', action='store_true', help='Use a separate local key and output in build/')
    args = parser.parse_args()
    home = sdk.java_home()
    android, tools = sdk.tools(args.offline)
    run = sdk.run
    signing = ROOT/'signing'/('local' if args.local else 'release')
    key, password = signing/'island.p12', signing/'password.txt'
    if not args.local and not (key.is_file() and password.is_file()):
        raise SystemExit('Restore signing/release or use --local for a personal build.')
    if BUILD.exists():
        shutil.rmtree(BUILD)
    for name in ('generated', 'classes', 'dex'):
        (BUILD/name).mkdir(parents=True)
    manifest = APP/'AndroidManifest.xml'
    version = ET.parse(manifest).getroot().get('{http://schemas.android.com/apk/res/android}versionName')
    run([tools/'aapt2', 'compile', '--dir', APP/'res', '-o', BUILD/'resources.zip'])
    run([tools/'aapt2', 'link', '-o', BUILD/'unsigned.apk', '--manifest', manifest,
         '-I', android, '--java', BUILD/'generated', BUILD/'resources.zip'])
    sources = sorted((APP/'java').rglob('*.java')) + sorted((BUILD/'generated').rglob('*.java'))
    run([home/'bin/javac', '--release', '8', '-encoding', 'UTF-8', '-classpath', android,
         '-d', BUILD/'classes', *sources])
    run([home/'bin/java', '-cp', tools/'lib/d8.jar', 'com.android.tools.r8.D8', '--release',
         '--min-api', '26', '--lib', android, '--output', BUILD/'dex', *sorted((BUILD/'classes').rglob('*.class'))])
    with ZipFile(BUILD/'unsigned.apk', 'a') as z:
        for dex in (BUILD/'dex').glob('*.dex'):
            z.write(dex, dex.name)
    run([tools/'zipalign', '-f', '4', BUILD/'unsigned.apk', BUILD/'aligned.apk'])
    if args.local and not key.exists():
        signing.mkdir(mode=0o700, parents=True, exist_ok=True)
        with password.open('x') as f:
            password.chmod(0o600)
            f.write(secrets.token_urlsafe(32))
        run([home/'bin/keytool', '-genkeypair', '-keystore', key, '-storetype', 'PKCS12', '-alias', 'island',
             '-storepass:file', password, '-keyalg', 'RSA', '-keysize', '3072', '-validity', '10000',
             '-dname', 'CN=Let Island Local'])
        key.chmod(0o600)
    dist = BUILD if args.local else ROOT/'dist'
    dist.mkdir(exist_ok=True)
    apk = dist/f'Let-Island-{version}.apk'
    signer = [home/'bin/java', '-jar', tools/'lib/apksigner.jar']
    run([*signer, 'sign', '--ks', key, '--ks-key-alias', 'island', '--ks-pass', 'file:'+str(password),
         '--out', apk, BUILD/'aligned.apk'])
    run([*signer, 'verify', '--verbose', apk])
    run([tools/'zipalign', '-c', '4', apk])
    (dist/'SHA256SUMS').write_text(hashlib.sha256(apk.read_bytes()).hexdigest()+'  '+apk.name+'\n')
    print(apk)


if __name__ == '__main__':
    main()
