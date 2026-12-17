#!/usr/bin/env python3
"""Build a resource-only Wear OS APK using the repository's Android SDK helper."""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import secrets
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('android_tools', ROOT.parent/'devwidgets/build.py')
sdk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sdk)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--offline', action='store_true')
    p.add_argument('--validator', type=Path, help='Official Google wff-validator.jar')
    p.add_argument('--variant', choices=['stretch', 'pixel', 'bubble', 'arcs'], default='stretch')
    args = p.parse_args()
    app = ROOT/({'stretch': 'app', 'arcs': 'bubble'}.get(args.variant, args.variant))/'src/main'
    home = sdk.java_home()
    android, bt = sdk.tools(args.offline)
    run = sdk.run
    if args.validator:
        run([home/'bin/java', '-jar', args.validator, '1', app/'res/raw/watchface.xml'])
    build = ROOT/'build'/args.variant; build.mkdir(parents=True,exist_ok=True)
    dist = ROOT/'dist'; dist.mkdir(exist_ok=True)
    run([bt/'aapt2','compile','--dir',app/'res','-o',build/'resources.zip'])
    manifest = app/'AndroidManifest.xml'
    if args.variant == 'arcs':
        # A side-by-side build, never a replacement signed with a different key.
        tree = ET.parse(manifest)
        tree.getroot().set('package', 'dev.homelet.watchface.arcs')
        android_ns = 'http://schemas.android.com/apk/res/android'
        ET.register_namespace('android', android_ns)
        tree.find('application').set('{'+android_ns+'}label', 'Let Bubble Arcs')
        manifest = build/'AndroidManifest.xml'
        tree.write(manifest, encoding='utf-8', xml_declaration=True)
    run([bt/'aapt2','link','-o',build/'unsigned.apk','--manifest',manifest,
         '-I',android,build/'resources.zip'])
    run([bt/'zipalign','-f','4',build/'unsigned.apk',build/'aligned.apk'])
    # Bubble is a separate package, with its own key. Never replace the
    # original Stretch/Pixel signing identity when their key is unavailable.
    brand = {'stretch': 'Stretch', 'pixel': 'Pixel', 'bubble': 'Bubble', 'arcs': 'Bubble-Arcs'}[args.variant]
    signing=ROOT/'signing'
    if args.variant in ('bubble', 'arcs'):
        signing = signing/args.variant
    signing.mkdir(mode=0o700,parents=True,exist_ok=True)
    key=signing/'release.p12'; password=signing/'password.txt'
    if not key.exists():
        variants = (brand,) if args.variant in ('bubble', 'arcs') else ('Stretch', 'Pixel')
        if any(list(dist.glob(f'{prefix}-{variant}-[0-9]*.apk'))
               for prefix in ('Let', 'Homelet') for variant in variants):
            raise RuntimeError('Restore the original signing/ directory before updating this APK.')
        password.write_text(secrets.token_urlsafe(32)); password.chmod(0o600)
        run([home/'bin/keytool','-genkeypair','-keystore',key,'-storetype','PKCS12','-alias','homelet',
             '-storepass:env','HOMELET_WATCH_PASSWORD','-keypass:env','HOMELET_WATCH_PASSWORD',
             '-keyalg','RSA','-keysize','3072','-validity','10000','-dname','CN=Let Watch'],
            env=dict(os.environ,HOMELET_WATCH_PASSWORD=password.read_text()))
        key.chmod(0o600)
    version = ET.parse(app/'AndroidManifest.xml').getroot().get('{http://schemas.android.com/apk/res/android}versionName')
    apk=dist/f'Let-{brand}-{version}.apk'
    signer=[home/'bin/java','-jar',bt/'lib/apksigner.jar']
    run([*signer,'sign','--ks',key,'--ks-key-alias','homelet','--ks-pass','file:'+str(password),'--out',apk,build/'aligned.apk'])
    run([*signer,'verify','--verbose',apk])
    run([bt/'zipalign','-c','4',apk])
    with ZipFile(apk) as z:
        assert z.testzip() is None
        assert not any(n.endswith('.dex') for n in z.namelist()), 'WFF must be resource-only'
    (dist/'SHA256SUMS').write_text(''.join(hashlib.sha256(item.read_bytes()).hexdigest()+'  '+item.name+'\n' for item in sorted(dist.glob('*.apk'))))
    print(apk)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Build failed: {error}') from None
