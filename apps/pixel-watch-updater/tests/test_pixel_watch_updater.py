"""Unit tests for Let Pixel Watch Updater (watchface catalog, AXML parser, Wear ADB/mDNS, caching, and GLSL shader)."""
import ctypes as c
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_DIR.parents[1]
sys.path.insert(0, str(APP_DIR))

import watch_adb as adb
import watch_catalog as catalog
import render_cache as rcache


class WatchCatalogTests(unittest.TestCase):
    def test_discover_bubble_arcs_and_parse_real_watchface_apk(self):
        apps = catalog.discover_watchfaces(REPO_ROOT)
        by_key = {app.key: app for app in apps}
        self.assertEqual(set(by_key), {'bubble_arcs'})

        wf = by_key['bubble_arcs']
        self.assertEqual(wf.package, 'dev.homelet.watchface.arcs')
        self.assertTrue(wf.is_watchface)
        self.assertEqual(wf.source_version_name, '1.6')
        self.assertEqual(wf.source_version_code, 7)
        self.assertIsNotNone(wf.apk)
        self.assertEqual(wf.apk.package, 'dev.homelet.watchface.arcs')
        self.assertTrue(wf.apk.is_watchface)
        self.assertTrue(wf.apk.is_watch_app)
        self.assertEqual(wf.apk.version_name, '1.5')

    def test_app_status_transitions(self):
        apk = catalog.ApkInfo(Path('/tmp/wf.apk'), 'dev.homelet.watchface.arcs', '1.5', 6, 'Let Bubble Arcs', 102400, 0.0, True, True)
        app = catalog.ManagedWatchApp(
            key='bubble_arcs', title='Let Bubble Arcs', subtitle='', package='dev.homelet.watchface.arcs',
            icon_kind='watchface', project_dir=Path('/tmp'), apk=apk,
            source_version_name='1.5', source_version_code=6, build_cmd=[], can_build=True,
        )
        self.assertEqual(catalog.app_status(app, None)[0], 'disconnected')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('dev.homelet.watchface.arcs', False))[0], 'not_installed')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('dev.homelet.watchface.arcs', True, '1.4', 5))[0], 'update_ready')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('dev.homelet.watchface.arcs', True, '1.5', 6))[0], 'up_to_date')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('dev.homelet.watchface.arcs', True, '1.6', 7))[0], 'watch_newer')

        app.source_version_name = '1.6'
        app.source_version_code = 7
        self.assertEqual(catalog.app_status(app, adb.InstalledState('dev.homelet.watchface.arcs', True, '1.5', 6))[0], 'source_newer')

        app.apk = None
        self.assertEqual(catalog.app_status(app, None)[0], 'no_apk')

    def test_ui_strings_are_english(self):
        cyrillic = re.compile(r'[А-Яа-яЁё]')
        for rel in ('pixel_watch_updater.py', 'watch_adb.py', 'watch_catalog.py', 'watch_view.py', 'README.md'):
            text = (APP_DIR / rel).read_text()
            self.assertIsNone(cyrillic.search(text), f'Unexpected Cyrillic text in {rel}')


class WatchAdbTests(unittest.TestCase):
    def test_choose_watch_ignores_usb_pixel_phone(self):
        phone_only = (
            'List of devices attached\n'
            '4A121FDKD00123         device usb:1-2 product:blazer model:Pixel_10_Pro device:blazer transport_id:2\n'
        )
        self.assertIsNone(adb.choose_preferred_watch(adb.parse_devices_output(phone_only)))

        mixed = (
            'List of devices attached\n'
            '4A121FDKD00123         device usb:1-2 product:blazer model:Pixel_10_Pro device:blazer transport_id:2\n'
            '192.168.1.42:37891     device product:meridian model:Google_Pixel_Watch_4 device:meridian transport_id:4\n'
        )
        chosen = adb.choose_preferred_watch(adb.parse_devices_output(mixed))
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.serial, '192.168.1.42:37891')
        self.assertTrue(chosen.is_wireless)
        self.assertEqual(chosen.display_model, 'Google Pixel Watch 4')

    def test_parse_mdns_services(self):
        sample = (
            'List of discovered mdns services\n'
            'adb-4A123-xyz\t_adb-tls-connect._tcp\t192.168.1.42:37891\n'
            'studio-9876\t_adb-tls-pairing._tcp\t192.168.1.42:41235\n'
            'ignored-svc\t_other._tcp\t192.168.1.42:9999\n'
        )
        svcs = adb.parse_mdns_services(sample)
        self.assertEqual(len(svcs), 2)
        self.assertEqual(svcs[0].service_type, '_adb-tls-connect._tcp')
        self.assertEqual(svcs[0].endpoint, '192.168.1.42:37891')
        self.assertEqual(svcs[0].port, 37891)
        self.assertEqual(svcs[1].service_type, '_adb-tls-pairing._tcp')
        self.assertEqual(svcs[1].port, 41235)

    def test_endpoint_and_pairing_validation_and_stdin_secret(self):
        self.assertEqual(adb.validate_endpoint('192.168.1.42:37891'), '192.168.1.42:37891')
        self.assertEqual(adb.validate_pairing_code('123 456'), '123456')
        for bad in ('', '192.168.1.42', '192.168.1.42:99999', '192.168.1.42;id:5555'):
            with self.assertRaises(ValueError):
                adb.validate_endpoint(bad)
        for bad_code in ('', '12345', 'abcdef', '1234567'):
            with self.assertRaises(ValueError):
                adb.validate_pairing_code(bad_code)

        logged = []
        mock_proc = Mock(returncode=0, stdout='Successfully paired to 192.168.1.42:41235', stderr='')
        with patch.object(adb, 'adb_binary', return_value='/usr/bin/adb'), \
             patch.object(adb.subprocess, 'run', return_value=mock_proc) as run_mock:
            res = adb.pair_device('192.168.1.42:41235', '654321', on_line=logged.append)
        self.assertTrue(res.ok)
        # Pairing code must be passed on stdin, never in argv or logs
        self.assertNotIn('654321', run_mock.call_args.args[0])
        self.assertEqual(run_mock.call_args.kwargs.get('input'), '654321\n')
        self.assertFalse(any('654321' in line for line in logged))

    def test_battery_and_package_parsers_and_errors(self):
        batt = 'Current Battery Service state:\n  Dock powered: true\n  status: 2\n  level: 91\n'
        self.assertEqual(adb.parse_battery_dumpsys(batt), (91, True))

        pkg = 'Packages:\n  Package [dev.homelet.watchface.arcs] (123):\n    versionCode=6 minSdk=33\n    versionName=1.5\n'
        st = adb.parse_package_dumpsys('dev.homelet.watchface.arcs', pkg)
        self.assertTrue(st.installed)
        self.assertEqual(st.version_code, 6)
        self.assertEqual(st.version_name, '1.5')

        self.assertTrue(adb.classify_install_error('Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]').needs_reinstall)
        self.assertTrue(adb.classify_install_error('Failure [INSTALL_FAILED_VERSION_DOWNGRADE]').needs_downgrade)
        self.assertTrue(adb.classify_install_error('Failure [INSTALL_FAILED_USER_RESTRICTED]').needs_watch_confirm)


class RenderCacheTests(unittest.TestCase):
    def test_program_binary_and_frame_disk_cache_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d1 = rcache.shader_digest(b'vert', b'watch_v1')
            d2 = rcache.shader_digest(b'vert', b'watch_v2')
            self.assertNotEqual(d1, d2)

            rcache.save_program_binary(d1, 'Mesa|Test|3.3', 0x9123, b'\x01\x02watch-bin', root=root)
            self.assertEqual(rcache.load_program_binary(d1, 'Mesa|Test|3.3', root=root), (0x9123, b'\x01\x02watch-bin'))
            self.assertIsNone(rcache.load_program_binary(d2, 'Mesa|Test|3.3', root=root))

            key = rcache.frame_cache_key(d1, 16, 12, 0.28, 0.14, 1.15, 1.0, 0.0, (0.7, 0.8, 0.6))
            rgba = bytes([20, 200, 140, 255] * (16 * 12))
            rcache.save_frame(key, 16, 12, rgba, root=root)
            self.assertEqual(rcache.load_frame(key, 16, 12, root=root), rgba)
            self.assertIsNone(rcache.load_frame(key, 32, 12, root=root))


class WatchShaderTests(unittest.TestCase):
    def assert_closed_band(self, alpha):
        # Flood-fill the wrist opening in profile. A missing half, a gap at a
        # lug or an open clasp would let the fill reach the image boundary.
        pending = {(48, 48)}
        inside = set()
        while pending:
            x, y = pending.pop()
            if (x, y) in inside or alpha[y * 96 + x] >= 128:
                continue
            self.assertTrue(0 < x < 95 and 0 < y < 95, 'Open band in crown view')
            inside.add((x, y))
            pending.update(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
        self.assertGreater(len(inside), 2000, 'Wrist opening is missing or too small')

    def test_pixelwatch4_shader_fbo_cache_and_blit_pipeline(self):
        frag_path = APP_DIR / 'pixelwatch4.frag'
        self.assertTrue(frag_path.is_file())
        src = frag_path.read_bytes()
        self.assertIn(b'#version 330 core', src)
        self.assertIn(b'renderWatchScreen', src)
        self.assertIn(b'renderSensorBack', src)

        try:
            egl = c.CDLL('libEGL.so.1')
            gl = c.CDLL('libGL.so.1')
        except OSError:
            self.skipTest('EGL/GL libraries not available')

        egl.eglGetPlatformDisplay.argtypes = [c.c_uint, c.c_void_p, c.POINTER(c.c_int)]
        egl.eglGetPlatformDisplay.restype = c.c_void_p
        egl.eglInitialize.argtypes = [c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_int)]
        egl.eglChooseConfig.argtypes = [c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_void_p), c.c_int, c.POINTER(c.c_int)]
        egl.eglBindAPI.argtypes = [c.c_uint]
        egl.eglCreateContext.argtypes = [c.c_void_p, c.c_void_p, c.c_void_p, c.POINTER(c.c_int)]
        egl.eglCreateContext.restype = c.c_void_p
        egl.eglCreatePbufferSurface.argtypes = [c.c_void_p, c.c_void_p, c.POINTER(c.c_int)]
        egl.eglCreatePbufferSurface.restype = c.c_void_p
        egl.eglMakeCurrent.argtypes = [c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]

        dpy = egl.eglGetPlatformDisplay(0x31DD, None, None)
        if not dpy or not egl.eglInitialize(dpy, c.byref(c.c_int()), c.byref(c.c_int())):
            self.skipTest('Headless EGL surfaceless display unavailable')
        cfg = c.c_void_p()
        num = c.c_int()
        attrs = (c.c_int * 15)(0x3033, 1, 0x3024, 8, 0x3023, 8, 0x3022, 8, 0x3021, 8, 0x3040, 8, 0x3038, 0, 0)
        if not egl.eglChooseConfig(dpy, attrs, c.byref(cfg), 1, c.byref(num)) or num.value == 0:
            self.skipTest('No matching EGL OpenGL config')
        egl.eglBindAPI(0x30A2)
        ctx = egl.eglCreateContext(dpy, cfg, None, (c.c_int * 7)(0x3098, 3, 0x30FB, 3, 0x30FD, 1, 0x3038))
        surf = egl.eglCreatePbufferSurface(dpy, cfg, (c.c_int * 5)(0x3057, 96, 0x3056, 96, 0x3038))
        if not ctx or not surf or not egl.eglMakeCurrent(dpy, surf, surf, ctx):
            self.skipTest('Could not activate headless EGL context')

        import gi
        gi.require_version('Gtk', '3.0')
        gi.require_version('Gdk', '3.0')
        import watch_view as wv

        ident = wv._gl_identity(gl)
        digest = rcache.shader_digest(wv.VERTEX, src)
        with tempfile.TemporaryDirectory() as tmp:
            orig_root = rcache.cache_root
            rcache.cache_root = lambda: Path(tmp)
            try:
                prog = wv._compile_program(gl, wv.VERTEX, src, digest, ident)
                blit = wv._compile_program(gl, wv.VERTEX, wv.BLIT_FRAG)
                prog2 = wv._compile_program(gl, wv.VERTEX, src, digest, ident)
                gl.glDeleteProgram(prog2)

                vao = c.c_uint()
                fbo = c.c_uint()
                tex = c.c_uint()
                gl.glGenVertexArrays(1, c.byref(vao))
                gl.glGenFramebuffers(1, c.byref(fbo))
                gl.glGenTextures(1, c.byref(tex))
                gl.glBindTexture(0x0DE1, tex.value)
                gl.glTexParameteri(0x0DE1, 0x2801, 0x2600)
                gl.glTexParameteri(0x0DE1, 0x2800, 0x2600)
                gl.glTexImage2D(0x0DE1, 0, 0x8058, 96, 96, 0, 0x1908, 0x1401, None)

                gl.glBindFramebuffer(0x8D40, fbo.value)
                gl.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, tex.value, 0)
                self.assertEqual(gl.glCheckFramebufferStatus(0x8D40), 0x8CD5)
                gl.glViewport(0, 0, 96, 96)
                gl.glClearColor(c.c_float(0.0), c.c_float(0.0), c.c_float(0.0), c.c_float(0.0))
                gl.glClear(0x4000)
                gl.glUseProgram(prog)
                gl.glBindVertexArray(vao)
                gl.glUniform3f(gl.glGetUniformLocation(prog, b'accent'), c.c_float(0.71), c.c_float(0.83), c.c_float(0.68))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'u_progress'), c.c_float(0.5))

                def render(pose, state, quality):
                    yaw, pitch, zoom = wv.POSES[pose]
                    gl.glUniform4f(gl.glGetUniformLocation(prog, b'view'), c.c_float(96), c.c_float(96),
                                   c.c_float(yaw), c.c_float(pitch))
                    for key, value in ((b'zoom', zoom), (b'u_finish', 0), (b'u_time', 0),
                                       (b'u_state', state), (b'u_quality', quality)):
                        gl.glUniform1f(gl.glGetUniformLocation(prog, key), c.c_float(value))
                    gl.glDrawArrays(4, 0, 3)
                    raw = (c.c_ubyte * (96 * 96 * 4))()
                    gl.glReadPixels(0, 0, 96, 96, 0x1908, 0x1401, raw)
                    return bytes(raw)

                for pose in wv.POSES:
                    with self.subTest(pose=pose):
                        rgba = render(pose, 1, 1)
                        alpha = rgba[3::4]
                        self.assertTrue(any(alpha))
                        # The complete silhouette fits; no clipped strap at any edge.
                        self.assertFalse(any(alpha[:96] + alpha[-96:] + alpha[::96] + alpha[95::96]))
                        if pose == 'crown':
                            self.assert_closed_band(alpha)
                self.assert_closed_band(render('crown', 0, 0)[3::4])
                rgba = render('front', 1, 1)
                self.assertNotEqual(rgba, render('front', 0, 1))

                gl.glBindFramebuffer(0x8D40, 0)
                gl.glUseProgram(blit)
                gl.glActiveTexture(0x84C0)
                gl.glBindTexture(0x0DE1, tex.value)
                gl.glUniform1i(gl.glGetUniformLocation(blit, b'tex'), 0)
                gl.glDrawArrays(4, 0, 3)
                gl.glFinish()
                self.assertEqual(gl.glGetError(), 0)

                gl.glDeleteTextures(1, c.byref(tex))
                gl.glDeleteFramebuffers(1, c.byref(fbo))
                gl.glDeleteVertexArrays(1, c.byref(vao))
                gl.glDeleteProgram(prog)
                gl.glDeleteProgram(blit)
            finally:
                rcache.cache_root = orig_root


if __name__ == '__main__':
    unittest.main()
