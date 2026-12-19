"""Exercise the two extensions in an isolated Firefox profile using local pages only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Queue
import socket
import subprocess
import tempfile
import threading
import time
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
results = Queue()


class Pages(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith('/test/'):
            results.put(self.path)
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(b'<html><body><ytd-reel-shelf-renderer>Shorts</ytd-reel-shelf-renderer>'
                         b'<ytd-watch-flexy><ytd-comments>Comments</ytd-comments></ytd-watch-flexy></body></html>')


def instrument(name, dest, host):
    # Add a test driver only to a disposable copy. No privileged browser scripting.
    page = 'index.html' if name == 'startpage' else 'popup.html'
    with ZipFile(next((ROOT / name / 'dist').glob('*.zip'))) as orig, ZipFile(dest, 'w') as archive:
        for path in orig.namelist():
            if path not in ('manifest.json', page):
                archive.writestr(path, orig.read(path))
        manifest = json.loads(orig.read('manifest.json'))
        manifest['background'] = {'scripts': ['launch.js']}
        if name == 'youtube':
            manifest['content_scripts'][0]['matches'] = ['http://127.0.0.1/*']
            manifest['content_scripts'][0]['js'].append('check.js')
            manifest['content_scripts'][0]['run_at'] = 'document_idle'
            archive.writestr('check.js', '''
                if (location.pathname === '/fixture') setTimeout(() => {
                  const hidden = tag => getComputedStyle(document.querySelector(tag)).display === 'none';
                  location.replace('/test/' + (hidden('ytd-comments') && hidden('ytd-reel-shelf-renderer') ? 'filters' : 'error'));
                }, 400);
            ''')
        archive.writestr('manifest.json', json.dumps(manifest))
        archive.writestr('launch.js', f'browser.runtime.onInstalled.addListener(() => browser.tabs.create({{url:"{page}"}}));')
        archive.writestr(page, orig.read(page).replace(b'</body>', b'<script src="test.js" defer></script></body>'))
        driver = '''
            const el = s => document.querySelector(s);
            const wait = () => new Promise(resolve => setTimeout(resolve, 400));
            async function test() {
              await wait();
              if (el('#focus')?.tagName === 'BUTTON') {
                el('#focus').click(); await wait();
                if (document.querySelectorAll('input:checked').length !== 8) throw Error('preset');
                location.replace(host + '/fixture'); return;
              }
              if (!location.hash) {
                el('[data-theme=sage]').click(); await wait();
                el('#task-name').value = 'Test'; el('#new-task button').click(); await wait();
                el('#start').click(); await wait();
                location.hash = 'saved'; location.reload(); return;
              }
              if (document.documentElement.dataset.palette !== 'sage' || el('#phase').textContent !== 'Focusing' ||
                  el('#total').textContent !== '0 / 1') throw Error('state');
              el('#tasks input').click(); await wait();
              if (el('#total').textContent !== '1 / 1') throw Error('task');
              location.replace(host + '/test/startpage');
            }
            test().catch(error => location.replace(host + '/test/error-' + encodeURIComponent(error.message)));
        '''
        archive.writestr('test.js', 'const host = ' + json.dumps(host) + ';\n' + driver)


def install(port, packages):
    for _ in range(120):
        try:
            sock = socket.create_connection(('127.0.0.1', port), timeout=12)
            break
        except OSError:
            time.sleep(.1)
    else:
        raise TimeoutError('No Marionette listener')
    with sock, sock.makefile('rb') as stream:
        def read():
            size = b''
            while (byte := stream.read(1)) not in (b'', b':'):
                size += byte
            return json.loads(stream.read(int(size)))

        def call(index, command, **args):
            payload = json.dumps([0, index, command, args]).encode()
            sock.sendall(str(len(payload)).encode() + b':' + payload)
            reply = read()
            if reply[2]:
                raise RuntimeError(reply[2]['message'])
            return reply[3]

        read()
        session = call(1, 'WebDriver:NewSession', capabilities={'alwaysMatch': {}})
        print('Firefox', session['capabilities']['browserVersion'])
        for i, package in enumerate(packages, 2):
            call(i, 'Addon:Install', path=str(package), temporary=True)
        paths = {results.get(timeout=15), results.get(timeout=15)}
        assert paths == {'/test/startpage', '/test/filters'}, paths
        print('Startpage persistence, tasks, focus and YouTube filters passed')


def main():
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(('127.0.0.1', 0), Pages) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        prefs = {'marionette.port': port, 'browser.shell.checkDefaultBrowser': False,
                 'browser.aboutwelcome.enabled': False, 'datareporting.policy.dataSubmissionEnabled': False,
                 'extensions.update.enabled': False, 'network.captive-portal-service.enabled': False}
        Path(temp, 'user.js').write_text(''.join(f'user_pref({json.dumps(k)}, {json.dumps(v)});\n' for k,v in prefs.items()))
        packages = []
        for name in ('youtube', 'startpage'):
            packages.append(Path(temp, name + '.zip'))
            instrument(name, packages[-1], f'http://127.0.0.1:{server.server_port}')
        firefox = subprocess.Popen(['firefox', '--headless', '--no-remote', '--profile', temp, '--marionette', 'about:blank'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            install(port, packages)
        finally:
            firefox.terminate()
            firefox.wait(timeout=10)
            server.shutdown()


if __name__ == '__main__':
    main()
