#!/usr/bin/env python3
"""Compile independent plugins against an installed IntelliJ SDK; no downloads."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent


def archive(files):
    out = io.BytesIO()
    with ZipFile(out, 'w') as package:
        for name, content in sorted(files.items()):
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            package.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def build(component, sdk, jdk):
    resources = component / 'resources'
    data = {p.relative_to(resources).as_posix(): p.read_bytes() for p in resources.rglob('*') if p.is_file()}
    xml = ET.fromstring(data['META-INF/plugin.xml'])
    version = xml.findtext('version')
    assert xml.findtext('id') and version
    if (component / 'assets.py').exists():
        data.update(runpy.run_path(str(component / 'assets.py'))['assets']())
    for key in data:
        if key.endswith('.svg'):
            ET.fromstring(data[key])
    with tempfile.TemporaryDirectory() as work:
        classes = Path(work) / 'classes'
        classes.mkdir()
        classpath = os.pathsep.join(str(p / '*') for p in (sdk / 'lib', sdk / 'lib/modules'))
        if component.name == 'database-map':
            database = sdk / 'plugins/DatabaseTools/lib/modules/intellij.database.jar'
            if not database.is_file():
                raise SystemExit('database-map requires an SDK with Database Tools and SQL')
            classpath += os.pathsep + str(database)
        if component.name in ('build-monitor', 'code-pet'):
            runner = sdk / 'plugins/nativeDebug-plugin/lib/modules/intellij.cidr.runner.jar'
            if not runner.is_file():
                raise SystemExit(f'{component.name} requires a CLion or RustRover SDK with the native debugger')
            classpath += os.pathsep + str(runner)
        javac = [str(jdk / 'bin/javac'), '--release', '21', '-encoding', 'UTF-8', '-proc:none']
        sources = list((component / 'src').glob('*.java'))
        includes = component / 'shared.txt'
        if includes.exists():
            sources.extend(ROOT / 'shared' / name for name in includes.read_text().split())
        subprocess.run([*javac, '-cp', classpath, '-d', classes, *sorted(sources)], check=True)
        data.update({p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob('*.class')})
        for el in xml.iter():
            for k in ('class', 'implementation'):
                if k in el.attrib:
                    assert el.attrib[k].replace('.', '/') + '.class' in data, el.attrib[k]
        tests = sorted((component / 'tests').glob('*.java'))
        if tests:
            cp = os.pathsep.join((str(classes), str(resources), classpath))
            subprocess.run([*javac, '-cp', cp, '-d', classes, *tests], check=True)
            subprocess.run([str(jdk / 'bin/java'), '-ea', '-Djava.awt.headless=true', '-cp', cp, 'Tests'], check=True)
    dest = component / 'dist'
    dest.mkdir(exist_ok=True)
    name = 'let-' + component.name
    out = dest / f'{name}-{version}.zip'
    out.write_bytes(archive({f'{name}/lib/{name}.jar': archive(data)}))
    (dest / 'SHA256SUMS').write_text(hashlib.sha256(out.read_bytes()).hexdigest() + '  ' + out.name + '\n')
    print('Built', out.relative_to(ROOT))


def main():
    components = sorted(p.parent.parent.parent for p in ROOT.glob('*/resources/META-INF/plugin.xml'))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('components', nargs='*')
    parser.add_argument('--ide', type=Path, default=os.getenv('IDE_HOME'))
    parser.add_argument('--jdk', type=Path, default=os.getenv('JAVA_HOME'))
    args = parser.parse_args()
    if not args.ide or not (args.ide / 'lib').is_dir():
        parser.error('Pass --ide /path/to/IDE (directory containing lib/)')
    jdk = args.jdk or args.ide / 'jbr'
    if not (jdk / 'bin/javac').exists():
        if not shutil.which('javac'):
            parser.error('Pass --jdk /path/to/JDK')
        jdk = Path(shutil.which('javac')).resolve().parents[1]
    for name in args.components:
        if ROOT / name not in components:
            parser.error('Unknown plugin: ' + name)
    for component in components:
        if not args.components or component.name in args.components:
            build(component, args.ide, jdk)


if __name__ == '__main__':
    main()
