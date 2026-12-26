#!/usr/bin/env python3
"""Build and sign a dependency-free Android app using official Android SDK tools.
Downloads missing tools from dl.google.com; reuses ANDROID_HOME/ANDROID_SDK_ROOT.
No Gradle, Android Studio or third-party Python packages are required.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
REPO = 'https://dl.google.com/android/repository/'
SDK = ROOT / '.toolchain' / 'android-sdk'
BUILD = ROOT / 'build'
APP = ROOT / 'app/src/main'
TOOLS_VERSION = '35.0.0'
PLATFORM = 'android-35'


def local_name(tag):
    return tag.rsplit('}', 1)[-1]


def child(node, name):
    return next((c for c in node if local_name(c.tag) == name), None)


def content(node, name):
    item = child(node, name)
    return item.text.strip() if item is not None and item.text else ''


def run(args, **kwargs):
    # Signing arguments contain file/env references, never passwords.
    subprocess.run([str(x) for x in args], check=True, **kwargs)


def java_home():
    candidates = []
    if os.environ.get('JAVA_HOME'): candidates.append(Path(os.environ['JAVA_HOME']))
    if shutil.which('javac'): candidates.append(Path(shutil.which('javac')).resolve().parent.parent)
    candidates += list((Path.home()/'.local/share/JetBrains/Toolbox/apps').glob('*/jbr'))
    for home in candidates:
        if (home/'bin/java').is_file() and (home/'bin/javac').is_file() and (home/'bin/keytool').is_file(): return home
    raise RuntimeError('JDK is missing. Install JDK 17+ or set JAVA_HOME.')


def download(url, path):
    print('Download:', url, flush=True)
    req = urllib.request.Request(url, headers={'User-Agent':'LetWidgetsBuilder/2.0'})
    with urllib.request.urlopen(req, timeout=60) as response, path.open('wb') as dest:
        shutil.copyfileobj(response, dest)


def install_sdk_package(package, directory):
    SDK.mkdir(parents=True, exist_ok=True)
    metadata = ROOT/'.toolchain/repository.xml'
    if not metadata.exists():
        partial = metadata.with_suffix('.download')
        download(REPO+'repository2-1.xml', partial); partial.replace(metadata)
    tree = ET.parse(metadata)
    node = next((n for n in tree.iter() if local_name(n.tag)=='remotePackage' and n.get('path')==package), None)
    if node is None: raise RuntimeError('SDK package not found: '+package)
    hosts = {'Linux':'linux', 'Darwin':'macosx', 'Windows':'windows'}
    archives = child(node, 'archives')
    archive = next((a for a in archives if content(a,'host-os') in ('',hosts.get(platform.system()))),None)
    if archive is None: raise RuntimeError('Unsupported build host')
    complete = child(archive,'complete')
    filename = content(complete,'url')
    if '://' in filename or '..' in filename: raise RuntimeError('Unexpected SDK archive URL')
    cache = ROOT/'.toolchain'/Path(filename).name
    expected = content(complete,'checksum')
    size = int(content(complete,'size'))
    if not cache.exists() or cache.stat().st_size != size:
        partial = cache.with_suffix(cache.suffix+'.download')
        download(REPO+filename,partial); partial.replace(cache)
    digest = hashlib.sha1(cache.read_bytes()).hexdigest()
    if cache.stat().st_size != size or digest.lower()!=expected.lower():
        raise RuntimeError('SDK archive verification failed: '+str(cache))
    staging = ROOT/'.toolchain/unpack'
    if staging.exists(): shutil.rmtree(staging)
    staging.mkdir()
    with ZipFile(cache) as z:
        for item in z.infolist():
            path = staging/item.filename
            if not path.resolve().is_relative_to(staging.resolve()): raise RuntimeError('Unsafe SDK archive path')
            z.extract(item,staging)
            if path.is_file(): path.chmod((item.external_attr >> 16) & 0o777 or 0o644)
    # Official archives have one top-level package directory.
    children = list(staging.iterdir())
    source = children[0] if len(children)==1 and children[0].is_dir() else staging
    directory.parent.mkdir(parents=True,exist_ok=True)
    if directory.exists(): shutil.rmtree(directory)
    shutil.copytree(source,directory)
    shutil.rmtree(staging)


def tools(offline):
    roots = [Path(os.environ[k]) for k in ('ANDROID_HOME','ANDROID_SDK_ROOT') if os.environ.get(k)]
    roots += [Path.home()/'Android/Sdk', SDK]
    android = next((p/'platforms'/PLATFORM/'android.jar' for p in roots if (p/'platforms'/PLATFORM/'android.jar').is_file()),None)
    build_tools = next((p/'build-tools'/TOOLS_VERSION for p in roots if (p/'build-tools'/TOOLS_VERSION/'aapt2').is_file()),None)
    if android is None:
        if offline: raise RuntimeError('Android SDK platform 35 is not installed; network is required for first build.')
        install_sdk_package('platforms;'+PLATFORM, SDK/'platforms'/PLATFORM)
        android = SDK/'platforms'/PLATFORM/'android.jar'
    if build_tools is None:
        if offline: raise RuntimeError('Android build-tools 35.0.0 are not installed.')
        install_sdk_package('build-tools;'+TOOLS_VERSION, SDK/'build-tools'/TOOLS_VERSION)
        build_tools = SDK/'build-tools'/TOOLS_VERSION
    return android,build_tools


def validate_version(name, code):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+\-]{0,99}', name):
        raise ValueError('Version name must be 1–100 safe filename characters.')
    if not 1 <= int(code) <= 2100000000:
        raise ValueError('Version code must be between 1 and 2100000000.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline',action='store_true',help='Fail rather than download missing SDK tools')
    parser.add_argument('--compile-sdk', default='35', choices=['35','36'])
    parser.add_argument('--build-tools', default='35.0.0', choices=['35.0.0','36.0.0'])
    identity=parser.add_mutually_exclusive_group()
    identity.add_argument('--standalone', action='store_true', help='Build the standalone release package')
    identity.add_argument('--preview', action='store_true', help='Build a side-by-side preview with a separate package and key')
    parser.add_argument('--version-name', help='Override the APK version name without editing source files')
    parser.add_argument('--version-code', type=int, help='Override the Android update version code')
    parser.add_argument('--signing-dir', type=Path, help='Directory containing release.p12 and password.txt')
    parser.add_argument('--require-signing-key', action='store_true', help='Fail if signing material is missing; never create a new key')
    parser.add_argument('--output-dir', type=Path, help='APK, source archive and checksum destination')
    args=parser.parse_args()
    ns='{http://schemas.android.com/apk/res/android}'
    source_tree=ET.parse(APP/'AndroidManifest.xml')
    version=args.version_name or source_tree.getroot().get(ns+'versionName')
    version_code=args.version_code if args.version_code is not None else int(source_tree.getroot().get(ns+'versionCode'))
    validate_version(version, version_code)
    signing=args.signing_dir or ROOT/'signing'/('preview' if args.preview else 'standalone' if args.standalone else '.')
    key=signing/'release.p12'; password=signing/'password.txt'
    if (args.require_signing_key or os.environ.get('GITHUB_ACTIONS')=='true') and (not key.is_file() or not password.is_file()):
        raise RuntimeError('Release signing material is missing. Configure DEVWIDGETS_KEYSTORE_BASE64 and DEVWIDGETS_KEYSTORE_PASSWORD; refusing to generate a replacement key.')
    global PLATFORM, TOOLS_VERSION
    PLATFORM='android-'+args.compile_sdk; TOOLS_VERSION=args.build_tools
    if not args.standalone and not args.preview and not key.exists() and list((ROOT/'dist').glob('*.apk')):
        raise RuntimeError('Original update signing key is missing. Restore signing/ or use --standalone for a separate app.')
    home=java_home(); android,bt=tools(args.offline)
    print('JDK:',home); print('SDK:',android.parent)
    if BUILD.exists(): shutil.rmtree(BUILD)
    for folder in ('generated','classes','dex'): (BUILD/folder).mkdir(parents=True)
    manifest=APP/'AndroidManifest.xml'
    if args.standalone or args.preview or args.version_name is not None or args.version_code is not None:
        tree=source_tree; node=tree.getroot()
        node.set(ns+'versionName',version); node.set(ns+'versionCode',str(version_code))
        if args.standalone or args.preview:
            package=node.get('package')
            node.set('package','local.monochrome.devwidgets.preview' if args.preview else 'local.monochrome.devwidgets')
            for item in node.iter():
                if args.preview and item.get(ns+'label','').startswith('LetWidgets'):
                    item.set(ns+'label',item.get(ns+'label').replace('LetWidgets','LetWidgets Preview',1))
                for attr in ('name','targetActivity'):
                    value=item.get(ns+attr,'')
                    if value.startswith('.'): item.set(ns+attr,package+value)
        manifest=BUILD/'AndroidManifest.xml'; tree.write(manifest,encoding='utf-8',xml_declaration=True)
    run([bt/'aapt2','compile','--dir',APP/'res','-o',BUILD/'resources.zip'])
    run([bt/'aapt2','link','-o',BUILD/'unsigned.apk','--manifest',manifest,'--custom-package','local.monochrome.widget',
         '-I',android,'--java',BUILD/'generated','--min-sdk-version','26','--target-sdk-version','35',BUILD/'resources.zip'])
    sources=sorted((APP/'java').rglob('*.java'))+sorted((BUILD/'generated').rglob('*.java'))
    run([home/'bin/javac','--release','8','-encoding','UTF-8','-classpath',android,'-d',BUILD/'classes',*sources])
    classes=sorted((BUILD/'classes').rglob('*.class'))
    run([home/'bin/java','-cp',bt/'lib/d8.jar','com.android.tools.r8.D8','--release','--min-api','26',
         '--lib',android,'--output',BUILD/'dex',*classes])
    with ZipFile(BUILD/'unsigned.apk','a') as z:
        for dex in (BUILD/'dex').glob('*.dex'): z.write(dex,dex.name)
    run([bt/'zipalign','-f','4',BUILD/'unsigned.apk',BUILD/'aligned.apk'])
    signing.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not key.exists():
        if not password.exists():
            password.write_text(secrets.token_urlsafe(32)); password.chmod(0o600)
        env=dict(os.environ, WIDGET_SIGNING_PASSWORD=password.read_text().strip())
        run([home/'bin/keytool','-genkeypair','-keystore',key,'-storetype','PKCS12','-alias','monochrome',
             '-storepass:env','WIDGET_SIGNING_PASSWORD','-keypass:env','WIDGET_SIGNING_PASSWORD',
             '-keyalg','RSA','-keysize','3072','-validity','10000','-dname','CN=LetWidgets'],env=env)
        key.chmod(0o600)
    if not password.is_file(): raise RuntimeError('Signing password file missing; preserve the original signing folder.')
    dist=args.output_dir or (ROOT/'dist/preview' if args.preview else ROOT/'dist')
    dist.mkdir(parents=True,exist_ok=True)
    apk=dist/('LetWidgets-'+version+('-preview' if args.preview else '-standalone' if args.standalone else '')+'.apk')
    signer=[home/'bin/java','-jar',bt/'lib/apksigner.jar']
    run([*signer,'sign','--ks',key,'--ks-key-alias','monochrome','--ks-pass','file:'+str(password),
         '--out',apk,BUILD/'aligned.apk'])
    run([*signer,'verify','--verbose','--print-certs',apk])
    run([bt/'zipalign','-c','4',apk])
    with ZipFile(apk) as z:
        assert z.testzip() is None and 'classes.dex' in z.namelist()
    source_archive=dist/'LetWidgets-source.zip'
    source_files=[ROOT/'README.md',ROOT/'build.py',ROOT/'release.py',ROOT/'.gitignore',ROOT/'CONTRIBUTORS.md',ROOT/'analog-faces.webp',ROOT/'pixel-widgets.webp']
    source_files.extend(p for folder in ('app','tests','tools') for p in (ROOT/folder).rglob('*')
                        if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.class'))
    with ZipFile(source_archive,'w',ZIP_DEFLATED) as z:
        for path in sorted(source_files):z.write(path,'letwidgets/'+str(path.relative_to(ROOT)))
        z.writestr('letwidgets/BUILD-INFO.json',json.dumps({'version_name':version,'version_code':version_code,
            'standalone':args.standalone,'preview':args.preview,'compile_sdk':args.compile_sdk,'build_tools':args.build_tools},indent=2)+'\n')
    (dist/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in (apk,source_archive)))
    print('INSTALLABLE APK:',apk)

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as e:
        print('BUILD FAILED:',e,file=sys.stderr); sys.exit(1)
