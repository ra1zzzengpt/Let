"""Let staging, backups and installation primitives; no actions run on import."""
from __future__ import annotations
import configparser
from datetime import datetime
import hashlib
import importlib.util
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
COMPONENTS = ('dots', 'zen', 'firefox', 'clion', 'rustrover', 'telegram', 'android', 'sddm')
# Optional video wallpaper backend: mpvpaper (AUR on vanilla Arch) and ffmpeg.
DOT_PACKAGES = '''fastfetch ffmpeg pacman-contrib hyprland waybar fuzzel kitty mako hyprlock hypridle grim slurp satty wf-recorder gst-plugin-gtk gst-libav gst-plugins-base gst-plugins-good gst-python wl-clipboard cliphist tesseract tesseract-data-eng tesseract-data-rus brightnessctl wireplumber pipewire pipewire-pulse libpulse xdg-desktop-portal xdg-desktop-portal-hyprland hyprpolkitagent ttf-jetbrains-mono ttf-nerd-fonts-symbols-mono noto-fonts playerctl cava libnotify networkmanager iproute2 bluez bluez-utils upower power-profiles-daemon python python-gobject python-cairo python-pillow gtk3 gtksourceview4 md4c gtk-layer-shell gcc pkgconf json-glib'''.split()


def run(argv, **kw):
    print('$ ' + shlex.join(map(str, argv)), flush=True)
    return subprocess.run([str(x) for x in argv], check=True, **kw)


def validate_user(username, host, port):
    username, host = username.strip(), host.strip()
    if host.startswith('[') and host.endswith(']') and ':' in host:host=host[1:-1]
    if username and (not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?', username) or '--' in username):
        raise ValueError('GitHub: нужен ник, а не ссылка на профиль.')
    if not str(port).isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError('Порт должен быть от 1 до 65535.')
    if host:
        if '%' in host:raise ValueError('Scoped IPv6 не поддерживается; укажите обычный IP или hostname.')
        try:
            host = str(ipaddress.ip_address(host))
        except ValueError:
            if ':' in host or re.fullmatch(r'[\d.]+', host):
                raise ValueError('Некорректный IP-адрес.')
            host = host.encode('idna').decode('ascii').lower()
            if len(host) > 253 or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in host.split('.')):
                raise ValueError('Сервер: имя хоста или IP без протокола, пути и порта.')
    return username, host, int(port)


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError('План должен быть JSON-объектом.')
    if plan.get('version',1)!=1:raise ValueError('Неизвестная версия плана.')
    if not isinstance(plan.get('components'),list) or not all(isinstance(c,str) for c in plan['components']):
        raise ValueError('components должен быть списком названий компонентов.')
    for flag in ('packages','install_apps','services','reload'):
        if flag in plan and not isinstance(plan[flag],bool):raise ValueError(flag+' должен быть true или false.')
    unknown = set(plan.get('components', [])) - set(COMPONENTS)
    if unknown:
        raise ValueError('Неизвестные компоненты: ' + ', '.join(sorted(unknown)))
    if not plan.get('components'):
        raise ValueError('Выберите хотя бы один компонент.')
    user = plan.setdefault('user', {})
    user['github'], user['host'], user['port'] = validate_user(user.get('github', ''), user.get('host', ''), user.get('port', 22))
    agent_url = str(user.get('agent_url') or '').strip()
    if agent_url:
        parsed = urlsplit(agent_url)
        if (parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.username
                or parsed.password or parsed.query or parsed.fragment or len(agent_url) > 300):
            raise ValueError('Агент: укажите http:// или https:// адрес без параметров и учётных данных.')
        agent_url = agent_url.rstrip('/')
    agent_token = user.get('agent_token') or ''
    if not isinstance(agent_token, str):
        raise ValueError('Токен агента должен быть строкой.')
    agent_token = agent_token.strip()
    if len(agent_token) > 512 or any(ord(char) < 32 or ord(char) == 127 for char in agent_token):
        raise ValueError('Токен агента: не более 512 символов без управляющих знаков.')
    user['agent_url'], user['agent_token'] = agent_url, agent_token
    if plan.get('browser', 'zen') not in ('zen', 'firefox'):
        raise ValueError('Браузер должен быть zen или firefox.')
    if plan.get('file_manager', 'nautilus') not in ('nautilus', 'thunar', 'dolphin'):
        raise ValueError('Неизвестный файловый менеджер.')
    weather = plan.get('weather')
    if weather:
        lat, lon = float(weather['latitude']), float(weather['longitude'])
        if not math.isfinite(lat) or not math.isfinite(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError('Некорректные координаты погоды.')
        if not str(weather.get('city','')).strip():
            raise ValueError('Укажите название города.')
        weather.update(latitude=lat, longitude=lon)
    monitor=plan.get('monitor')
    if monitor:
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+',monitor['name']) or not 0.5<=float(monitor['scale'])<=4:
            raise ValueError('Некорректные параметры монитора.')
        monitor['scale']=float(monitor['scale'])
    for browser,path in plan.get('profiles',{}).items():
        if browser not in ('zen','firefox') or browser not in plan['components']:raise ValueError('Профиль указан для невыбранного браузера.')
        if path is not None and (not isinstance(path,str) or not path.strip()):raise ValueError('Путь профиля должен быть строкой или null.')
    for component,version in plan.get('ide_versions',{}).items():
        product={'clion':'CLion','rustrover':'RustRover'}.get(component)
        if not product or component not in plan['components'] or not re.fullmatch(product+r'[A-Za-z0-9._-]+',version):
            raise ValueError('Некорректный каталог или компонент IDE.')
    seen=set()
    for row in plan.get('session', []):
        if row['name'] not in ('CLion', 'RustRover', 'Zen', 'Firefox', 'Telegram', 'Kitty', 'WezTerm'):
            raise ValueError('Неизвестное приложение в раскладке.')
        if not str(row['workspace']).isdigit() or not 1 <= int(row['workspace']) <= 99:
            raise ValueError('Рабочий стол должен быть от 1 до 99.')
        if row['name'] in seen:raise ValueError('Приложение в раскладке указано дважды.')
        row['workspace']=int(row['workspace']);seen.add(row['name'])
    return plan


def default_session(browser='zen'):
    return [dict(name=name, workspace=ws) for name,ws in [('CLion',1),('RustRover',2),('Zen' if browser=='zen' else 'Firefox',3),('Telegram',3),('Kitty',4),('WezTerm',4)]]


def profile_candidates(browser, home=None):
    home = home or Path.home()
    config = Path(os.environ.get('XDG_CONFIG_HOME', str(home/'.config')))
    bases = ([config/'zen', home/'.zen', home/'.var/app/app.zen_browser.zen/.zen'] if browser=='zen'
             else [config/'mozilla/firefox', home/'.mozilla/firefox', home/'.var/app/org.mozilla.firefox/.mozilla/firefox', home/'snap/firefox/common/.mozilla/firefox'])
    results = []
    for base in bases:
        ini = configparser.ConfigParser(interpolation=None)
        try:
            ini.read(base/'profiles.ini')
            for section in ini.sections():
                if not section.startswith('Profile') or not ini.has_option(section,'Path'): continue
                item = Path(ini[section]['Path'])
                if ini[section].get('IsRelative','1')=='1': item=base/item
                item=item.expanduser().resolve()
                if (item/'prefs.js').is_file() and item not in results: results.append(item)
        except (OSError, configparser.Error):
            continue
    return results


def ide_versions(product, config_home):
    return sorted(p.name for p in (config_home/'JetBrains').glob(product+'*') if p.is_dir())


def exists(path):
    return path.exists() or path.is_symlink()


def remove(path):
    if path.is_symlink() or path.is_file(): path.unlink()
    elif path.is_dir(): shutil.rmtree(path)


def copy_item(source, target):
    if source.is_symlink(): target.symlink_to(os.readlink(source))
    elif source.is_dir(): shutil.copytree(source, target, symlinks=True)
    else: shutil.copy2(source, target)


def fingerprint(path):
    if path.is_symlink(): return 'link:' + os.readlink(path)
    if not path.exists(): return 'missing'
    if path.is_file(): return 'file:' + hashlib.sha256(path.read_bytes()).hexdigest()
    digest = hashlib.sha256()
    for item in sorted(path.rglob('*')):
        digest.update(str(item.relative_to(path)).encode())
        if item.is_symlink(): digest.update(('link:'+os.readlink(item)).encode())
        elif item.is_file(): digest.update(hashlib.sha256(item.read_bytes()).digest())
    return 'dir:' + digest.hexdigest()


class Transaction:
    def __init__(self, state):
        self.state = state
        self.backup = state/'backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        (self.backup/'files').mkdir(parents=True, mode=0o700)
        self.entries = []
        self.seen = set()
        self.journal()

    def journal(self, complete=False):
        temporary=self.backup/'manifest.tmp'
        temporary.write_text(json.dumps({'version':1,'complete':complete,'entries':self.entries},ensure_ascii=False,indent=2)+'\n')
        temporary.replace(self.backup/'manifest.json')

    def capture(self, path):
        # Do not resolve the last component: replacing a config symlink must not overwrite its target.
        path=Path(os.path.abspath(path))
        if str(path) in self.seen: return
        saved=str(len(self.entries))
        present=exists(path)
        if present: copy_item(path,self.backup/'files'/saved)
        self.entries.append({'path':str(path),'saved':saved,'existed':present})
        self.seen.add(str(path));self.journal()

    def link(self, path, target):
        self.capture(path);path.parent.mkdir(parents=True,exist_ok=True)
        remove(path);path.symlink_to(target)

    def write(self, path, content):
        self.capture(path);path.parent.mkdir(parents=True,exist_ok=True)
        remove(path);path.write_text(content)

    def replace(self, source, target):
        self.capture(target);target.parent.mkdir(parents=True,exist_ok=True)
        remove(target);copy_item(source,target)

    def commit(self):
        for item in self.entries: item['installed']=fingerprint(Path(item['path']))
        self.journal(complete=True)
        (self.state/'last-backup').write_text(str(self.backup)+'\n')

    def undo(self):
        restore(self.backup, check=False)


def restore(backup, check=True):
    if (backup/'restored').exists():raise ValueError('Эта резервная копия уже восстановлена.')
    manifest=json.loads((backup/'manifest.json').read_text())
    if manifest.get('version')!=1: raise ValueError('Неизвестный формат резервной копии.')
    entries=manifest['entries']
    for entry in entries:
        if entry['existed'] and not exists(backup/'files'/entry['saved']):raise ValueError('Резервная копия неполная; исходные файлы не изменены.')
    if check:
        for entry in entries:
            if 'installed' in entry and fingerprint(Path(entry['path'])) != entry['installed']:
                raise ValueError('После установки изменён '+entry['path']+'. Сохраните свои правки перед откатом.')
    for entry in reversed(entries):
        path=Path(entry['path']);remove(path)
        if entry['existed']:
            path.parent.mkdir(parents=True,exist_ok=True);copy_item(backup/'files'/entry['saved'],path)
    (backup/'restored').write_text(datetime.now().isoformat()+'\n')


def prepare_dots(plan, destination, *, previous_bar=None):
    ignored=shutil.ignore_patterns('__pycache__','*.pyc','*.example.json','host.example.lua','host.lua','github.json','ssh.json','weather.json','session.json')
    shutil.copytree(ROOT/'dots/hyprland/config',destination,ignore=ignored)
    release = runpy.run_path(str(destination/'hypr/material/dots_update.py'))
    (destination/release['RECEIPT']).write_bytes(release['source_receipt'](ROOT/'dots/hyprland'))
    user=plan['user'];bar=destination/'waybar'
    (bar/'github.json').write_text(json.dumps({'username':user['github']},indent=2)+'\n')
    ssh={'host':user['host'],'port':user['port']}
    if user.get('agent_url'):ssh['agent_url']=user['agent_url']
    if user.get('agent_token'):
        token_file=bar/'agent.token'
        token_file.write_text(user['agent_token']+'\n')
        token_file.chmod(0o600)
        ssh['token_file']=token_file.name
    (bar/'ssh.json').write_text(json.dumps(ssh,indent=2)+'\n')
    # Settings may have configured weather after installation, independently of the plan.
    show_weather = bool(plan.get('weather'))
    if previous_bar is not None and (previous_bar/'weather.json').is_file():
        shutil.copy2(previous_bar/'weather.json', bar/'weather.json')
        try:
            modules = json.loads((previous_bar/'config.jsonc').read_text())['group/date-weather']['modules']
        except (OSError, ValueError, KeyError, TypeError):
            pass  # No prior Let panel choice; keep the plan's visibility.
        else:
            if isinstance(modules, list):
                show_weather = 'custom/weather' in modules
    elif show_weather:
        (bar/'weather.json').write_text(json.dumps(plan['weather'],ensure_ascii=False,indent=2)+'\n')
    rows=plan.get('session',default_session(plan.get('browser','zen')))
    (bar/'session.json').write_text(json.dumps({'apps':rows},indent=2)+'\n')
    cfg=json.loads((bar/'config.jsonc').read_text())
    motion=runpy.run_path(str(ROOT/'dots/hyprland/tools/waybar_motion.py'))
    built=motion['build'](bar,cfg)
    if built: built[0].write_bytes(built[1])
    if not user['github']: cfg['modules-right']=[x for x in cfg['modules-right'] if x!='custom/github']
    if not (user['host'] or user.get('agent_url')): cfg['modules-right']=[x for x in cfg['modules-right'] if x!='custom/ssh']
    if not show_weather: cfg['group/date-weather']['modules'].remove('custom/weather')
    if not rows: cfg['modules-left']=[x for x in cfg['modules-left'] if x!='custom/session']
    cfg['custom/session']['tooltip-format']='Start development session\n'+'\n'.join(f"{r['workspace']} · {r['name']}" for r in rows)
    (bar/'config.jsonc').write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')
    keybinds=destination/'hypr/config/keybinds.lua'
    text=keybinds.read_text().replace('"zen-browser"','"firefox"' if plan.get('browser')=='firefox' else '"zen-browser"')
    text=text.replace('"nautilus"',json.dumps(plan.get('file_manager','nautilus')))
    keybinds.write_text(text)
    # No source host.lua: another laptop's output/scale must never be applied automatically.
    monitor=plan.get('monitor')
    if monitor:
        name=monitor['name'];scale=float(monitor['scale'])
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+',name) or not 0.5 <= scale <= 4: raise ValueError('Некорректные параметры монитора.')
        (destination/'hypr/host.lua').write_text(f'hl.monitor({{ output = "{name}", mode = "preferred", position = "auto", scale = {scale} }})\n')


def validate_hypr(path):
    if not shutil.which('hyprland'): raise RuntimeError('Hyprland не установлен. Установите зависимости или уберите dots из плана.')
    with tempfile.TemporaryDirectory(prefix='homelet-verify-') as tmp:
        config=Path(tmp);(config/'hypr').symlink_to(path/'hypr')
        result=run(['hyprland','--verify-config','-c',path/'hypr/hyprland.lua'],env=dict(os.environ,XDG_CONFIG_HOME=str(config)),capture_output=True,text=True,timeout=30)
        if 'config ok' not in result.stdout+result.stderr: raise RuntimeError('Hyprland не принял конфиг:\n'+result.stdout+result.stderr)


def browser_profile(browser, profile):
    profile=Path(profile).expanduser().resolve()
    if not (profile/'prefs.js').is_file(): raise ValueError(f'Не найден профиль {browser}: {profile}. Запустите браузер один раз или укажите другой путь.')
    if profile.is_relative_to(ROOT): raise ValueError('Рабочий профиль браузера не должен находиться внутри репозитория.')
    chrome=profile/'chrome'
    if chrome.is_symlink() or (profile/'user.js').is_symlink(): raise ValueError('Для профиля с symlink chrome/user.js требуется ручная установка.')
    return profile


def install_browser(browser, profile, tx):
    profile=browser_profile(browser,profile)
    chrome=profile/'chrome';folder='monochrome' if browser=='zen' else 'firefox-monochrome'
    for relative in ['userChrome.css','userContent.css',folder]: tx.capture(chrome/relative)
    tx.capture(profile/'user.js')
    module_path=ROOT/'themes'/browser/'install.py'
    spec=importlib.util.spec_from_file_location('homelet_browser_'+browser,module_path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.install(profile)
    userjs=profile/'user.js';old=userjs.read_text() if userjs.exists() else ''
    begin='// BEGIN HOMELET STYLES';end='// END HOMELET STYLES'
    if (begin in old)!=(end in old): raise ValueError('Неполный блок Let в user.js')
    old=re.sub(re.escape(begin)+r'.*?'+re.escape(end)+r'\n?', '', old, flags=re.S)
    tx.write(userjs,old.rstrip('\n')+'\n'+begin+'\nuser_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\n'+end+'\n')


def install_ide(component, version, data, tx):
    product={'clion':'CLion','rustrover':'RustRover'}[component]
    if not re.fullmatch(product+r'[A-Za-z0-9._-]+',version): raise ValueError('Некорректный каталог IDE.')
    filename='Monochrome-Dark.zip' if component=='clion' else 'Monochrome-Dark-RustRover.zip'
    archive=ROOT/'themes'/component/'dist'/filename
    with tempfile.TemporaryDirectory(prefix='homelet-ide-') as tmp:
        with ZipFile(archive) as z:
            for name in z.namelist():
                if Path(name).is_absolute() or '..' in Path(name).parts: raise ValueError('Некорректный путь в архиве темы.')
            z.extractall(tmp)
        for source in Path(tmp).iterdir(): tx.replace(source,data/'JetBrains'/version/'plugins'/source.name)


def artifact_files(components):
    files=[]
    for component in components:
        if component in ('zen','firefox'):
            files.append(ROOT/'themes'/component/'dist'/('Monochrome-Dark-'+component.capitalize()+'.zip'))
        if component in ('clion','rustrover'):
            stem='Monochrome-Dark' if component=='clion' else 'Monochrome-Dark-RustRover'
            files.extend(ROOT/'themes'/component/'dist'/(stem+suffix) for suffix in ('.zip','.icls'))
        if component=='telegram':
            files += [ROOT/'themes/telegram/dist'/name for name in ['Monochrome-Dark.tdesktop-theme','Monochrome-Dark.attheme']]
        if component=='android':
            import xml.etree.ElementTree as ET
            version=ET.parse(ROOT/'apps/android/letwidgets/app/src/main/AndroidManifest.xml').getroot().get('{http://schemas.android.com/apk/res/android}versionName')
            dist=ROOT/'apps/android/letwidgets/dist'
            candidates=[dist/f'{brand}-{version}{suffix}.apk' for brand in ('Let','LetWidgets','Homelet','DevWidgets') for suffix in ('-standalone','')]
            files.append(next((apk for apk in candidates if apk.is_file()),candidates[0]))
    for path in files:
        if not path.is_file(): raise ValueError('Не найден готовый файл: '+str(path))
    return files


def executable_present(name):
    if shutil.which(name): return True
    if name in ('clion','rustrover'):
        return any(os.access(Path.home()/'.local/share/JetBrains/Toolbox'/rel,os.X_OK) for rel in [f'scripts/{name}',f'apps/{name}/bin/{name}'])
    return False


def packages(plan):
    official=set(DOT_PACKAGES if 'dots' in plan['components'] else [])
    aur=set()
    if 'dots' in plan['components']: official.add(plan.get('file_manager','nautilus'))
    if 'sddm' in plan['components']: official.update(['sddm','qt6-declarative','qt6-svg','xorg-xinput'])
    if plan.get('install_apps'):
        selections={r['name'] for r in plan.get('session',[]) } if 'dots' in plan['components'] else set()
        if 'dots' in plan['components']:selections.add('Zen' if plan.get('browser','zen')=='zen' else 'Firefox')
        selections.update({'zen':'Zen','firefox':'Firefox','clion':'CLion','rustrover':'RustRover','telegram':'Telegram'}[c] for c in plan['components'] if c in ('zen','firefox','clion','rustrover','telegram'))
        mapping={'Zen':('zen-browser','zen-browser-bin',True),'Firefox':('firefox','firefox',False),
                 'CLion':('clion','clion',True),'RustRover':('rustrover','rustrover',True),
                 'Telegram':('Telegram','telegram-desktop',False),'Kitty':('kitty','kitty',False),'WezTerm':('wezterm','wezterm',False)}
        for name in selections:
            binary,package,is_aur=mapping[name]
            if not executable_present(binary): (aur if is_aur else official).add(package)
    return sorted(official),sorted(aur)


def install_packages(plan):
    if not plan.get('packages'): return
    if not shutil.which('pacman'): raise RuntimeError('Автоматическая установка пакетов поддерживает Arch/pacman.')
    official,aur=packages(plan)
    missing=[p for p in official if subprocess.run(['pacman','-Q',p],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode]
    if aur and not shutil.which('yay'):
        missing=sorted(set(missing)|{'git','base-devel','go'})
    if missing:
        # Full sync + upgrade, never an unsupported partial pacman -Sy installation.
        run(['sudo','pacman','-Syu','--needed',*missing])
    if aur:
        if not shutil.which('yay'):
            with tempfile.TemporaryDirectory(prefix='homelet-yay-') as tmp:
                checkout=Path(tmp)/'yay'
                run(['git','clone','https://aur.archlinux.org/yay.git',checkout])
                print('AUR yay PKGBUILD:',checkout/'PKGBUILD')
                print((checkout/'PKGBUILD').read_text())
                if input('Собрать и установить yay из этого PKGBUILD? [y/N]: ').strip().lower() not in ('y','yes','д','да'):
                    raise RuntimeError('Установка yay отменена; конфиги не изменены.')
                run(['makepkg','-si','--needed'],cwd=checkout)
        run(['yay','-S','--needed',*aur])
