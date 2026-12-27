"""Unit tests for Let Pixel Updater (APK catalog, AXML parser, ADB parsers, caching, and GLSL shader)."""
import ctypes as c
from pathlib import Path
import sys
import tempfile
import unittest

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_DIR.parents[1]
sys.path.insert(0, str(APP_DIR))

import adb_backend as adb
import apk_catalog as catalog
import render_cache as rcache


class ApkCatalogTests(unittest.TestCase):
    def test_discover_repo_apps_and_parse_real_apks(self):
        apps = catalog.discover_apps(REPO_ROOT)
        by_key = {app.key: app for app in apps}
        self.assertEqual(set(by_key), {'letwidgets', 'letisland'})

        lw = by_key['letwidgets']
        self.assertEqual(lw.package, 'local.monochrome.devwidgets')
        self.assertIsNotNone(lw.apk)
        self.assertEqual(lw.apk.package, 'local.monochrome.devwidgets')
        self.assertTrue(lw.apk.version_name)
        self.assertIsNotNone(lw.apk.version_code)

        island = by_key['letisland']
        self.assertEqual(island.package, 'local.let.island')
        self.assertIsNotNone(island.apk)
        self.assertEqual(island.apk.package, 'local.let.island')
        self.assertEqual(island.apk.version_name, '1.6')
        self.assertEqual(island.apk.version_code, 8)

    def test_app_status_transitions(self):
        apk = catalog.ApkInfo(Path('/tmp/demo.apk'), 'local.demo.app', '2.0', 20, 'Demo', 1024, 0.0)
        app = catalog.ManagedApp(
            key='demo', title='Demo', subtitle='', package='local.demo.app',
            icon_kind='widgets', project_dir=Path('/tmp'), apk=apk,
            source_version_name='2.0', source_version_code=20, build_cmd=[],
        )
        self.assertEqual(catalog.app_status(app, None)[0], 'disconnected')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('local.demo.app', False))[0], 'not_installed')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('local.demo.app', True, '1.9', 19))[0], 'update_ready')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('local.demo.app', True, '2.0', 20))[0], 'up_to_date')
        self.assertEqual(catalog.app_status(app, adb.InstalledState('local.demo.app', True, '2.1', 21))[0], 'phone_newer')

        app.source_version_name = '2.1'
        app.source_version_code = 21
        self.assertEqual(catalog.app_status(app, adb.InstalledState('local.demo.app', True, '2.0', 20))[0], 'source_newer')

        app.apk = None
        self.assertEqual(catalog.app_status(app, None)[0], 'no_apk')

    def test_ui_strings_are_english(self):
        import re
        cyrillic = re.compile(r'[А-Яа-яЁё]')
        for rel in ('pixel_updater.py', 'adb_backend.py', 'apk_catalog.py', 'pixel_view.py', 'README.md'):
            text = (APP_DIR / rel).read_text()
            self.assertIsNone(cyrillic.search(text), f'Unexpected Cyrillic text in {rel}')


class AdbBackendTests(unittest.TestCase):
    def test_parse_devices_and_prefer_pixel(self):
        sample = (
            'List of devices attached\n'
            'emulator-5554          device product:sdk_gphone model:Android_SDK device:emu64x transport_id:1\n'
            '4A121FDKD00123         device usb:1-2 product:blazer model:Pixel_10_Pro device:blazer transport_id:2\n'
            '192.168.1.44:5555      offline transport_id:3\n'
        )
        devices = adb.parse_devices_output(sample)
        self.assertEqual(len(devices), 3)
        preferred = adb.choose_preferred_device(devices)
        self.assertEqual(preferred.serial, '4A121FDKD00123')
        self.assertEqual(preferred.display_model, 'Pixel 10 Pro')

    def test_parse_battery_and_package_dumpsys(self):
        batt = (
            'Current Battery Service state:\n'
            '  AC powered: false\n'
            '  USB powered: true\n'
            '  status: 2\n'
            '  level: 87\n'
        )
        self.assertEqual(adb.parse_battery_dumpsys(batt), (87, True))

        pkg_dump = (
            'Packages:\n'
            '  Package [local.let.island] (abc):\n'
            '    versionCode=8 minSdk=26 targetSdk=36\n'
            '    versionName=1.6\n'
            '    lastUpdateTime=2026-12-26 23:45:00\n'
            '    runtime permissions:\n'
            '      android.permission.POST_NOTIFICATIONS: granted=true, flags=[ USER_SET ]\n'
        )
        st = adb.parse_package_dumpsys('local.let.island', pkg_dump)
        self.assertTrue(st.installed)
        self.assertEqual(st.version_code, 8)
        self.assertEqual(st.version_name, '1.6')
        self.assertTrue(st.permissions['post_notifications'])

        missing = adb.parse_package_dumpsys('local.let.island', 'Unable to find package: local.let.island\n')
        self.assertFalse(missing.installed)

    def test_classify_install_errors_and_package_validation(self):
        sig = adb.classify_install_error('Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures do not match]')
        self.assertFalse(sig.ok)
        self.assertTrue(sig.needs_reinstall)

        down = adb.classify_install_error('Failure [INSTALL_FAILED_VERSION_DOWNGRADE]')
        self.assertTrue(down.needs_downgrade)

        confirm = adb.classify_install_error('Failure [INSTALL_FAILED_USER_RESTRICTED: Install canceled by user]')
        self.assertTrue(confirm.needs_phone_confirm)

        with self.assertRaises(ValueError):
            adb._validate_package('local.let.island; rm -rf /')


class RenderCacheTests(unittest.TestCase):
    def test_program_binary_and_frame_disk_cache_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d1 = rcache.shader_digest(b'vert', b'frag_v1')
            d2 = rcache.shader_digest(b'vert', b'frag_v2')
            self.assertNotEqual(d1, d2)

            rcache.save_program_binary(d1, 'Mesa|Test|3.3', 0x9123, b'\x00\x01binary-data', root=root)
            loaded = rcache.load_program_binary(d1, 'Mesa|Test|3.3', root=root)
            self.assertEqual(loaded, (0x9123, b'\x00\x01binary-data'))
            self.assertIsNone(rcache.load_program_binary(d2, 'Mesa|Test|3.3', root=root))

            key = rcache.frame_cache_key(d1, 16, 12, 2.7, 0.14, 1.04, 1.0, 2.0, (0.7, 0.8, 0.6))
            rgba = bytes([0, 255, 128, 255] * (16 * 12))
            rcache.save_frame(key, 16, 12, rgba, root=root)
            self.assertEqual(rcache.load_frame(key, 16, 12, root=root), rgba)
            self.assertIsNone(rcache.load_frame(key, 32, 12, root=root))


class ShaderTests(unittest.TestCase):
    def test_pixel10pro_shader_fbo_cache_and_blit_pipeline(self):
        frag_path = APP_DIR / 'pixel10pro.frag'
        self.assertTrue(frag_path.is_file())
        src = frag_path.read_bytes()
        self.assertIn(b'#version 330 core', src)
        self.assertIn(b'studioEnv', src)
        self.assertIn(b'softShadow', src)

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
        import pixel_view as pv

        ident = pv._gl_identity(gl)
        digest = rcache.shader_digest(pv.VERTEX, src)
        with tempfile.TemporaryDirectory() as tmp:
            orig_root = rcache.cache_root
            rcache.cache_root = lambda: Path(tmp)
            try:
                prog = pv._compile_program(gl, pv.VERTEX, src, digest, ident)
                blit = pv._compile_program(gl, pv.VERTEX, pv.BLIT_FRAG)
                # Second compile should seamlessly reload from L1 binary cache if supported by driver
                prog2 = pv._compile_program(gl, pv.VERTEX, src, digest, ident)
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
                yaw, pitch, zoom = pv.POSES['hero']
                gl.glUniform4f(gl.glGetUniformLocation(prog, b'view'), c.c_float(96), c.c_float(96), c.c_float(yaw), c.c_float(pitch))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'zoom'), c.c_float(zoom))
                gl.glUniform3f(gl.glGetUniformLocation(prog, b'accent'), c.c_float(0.71), c.c_float(0.83), c.c_float(0.68))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'u_time'), c.c_float(1.2))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'u_state'), c.c_float(1.0))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'u_progress'), c.c_float(0.5))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'u_finish'), c.c_float(0.0))
                gl.glUniform1f(gl.glGetUniformLocation(prog, b'u_quality'), c.c_float(1.0))
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(4, 0, 3)

                raw = (c.c_ubyte * (96 * 96 * 4))()
                gl.glReadPixels(0, 0, 96, 96, 0x1908, 0x1401, raw)
                rgba = bytes(raw)
                # The default rear view should almost fill even a square viewport, without clipping.
                rows = [y for y in range(96) if any(rgba[y * 384 + 3:(y + 1) * 384:4])]
                self.assertGreaterEqual(len(rows), 86)
                self.assertGreater(rows[0], 0)
                self.assertLess(rows[-1], 95)

                # Sample the flash and dark IR window on the right of the camera bar.
                # glReadPixels starts at the bottom, unlike the UI coordinates here.
                def red(x, y):
                    return rgba[((95 - y) * 96 + x) * 4]

                self.assertGreater(red(61, 15), 210)
                self.assertLess(red(61, 20), 70)
                self.assertGreater(red(61, 18), red(61, 20) + 35)

                # Roundtrip frame through L2 disk cache and blit back to default surface
                fkey = rcache.frame_cache_key(digest, 96, 96, yaw, pitch, zoom, 1.0, 0.0, (0.71, 0.83, 0.68))
                rcache.save_frame(fkey, 96, 96, rgba)
                loaded_rgba = rcache.load_frame(fkey, 96, 96)
                self.assertEqual(loaded_rgba, rgba)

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
