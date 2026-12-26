"""No screen capture or access to the user's files, session bus or clipboard."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import cairo

ROOT = Path(__file__).resolve().parents[1] / 'config'
sys.path.insert(0, str(ROOT / 'hypr'))
import record
import clip_media as media
import clips


class RecordingTests(unittest.TestCase):
    def test_select_one_output_and_handle_rotation_and_scaling(self):
        monitors = [dict(name='Left', x=-720, y=0, width=1920, height=1080, scale=1.5, transform=1),
                    dict(name='Main', x=0, y=0, width=1920, height=1080, scale=1, focused=True)]
        self.assertEqual(record.output(monitors, ''), 'Main')
        self.assertEqual(record.output(monitors, '-720,0 720x1280'), 'Left')
        for area in ('-50,30 60x60', '0,0 0x0', 'invalid', '0,0 2000x1500'):
            with self.assertRaises(ValueError):
                record.output(monitors, area)

    def test_audio_and_microphone_commands_and_prefs(self):
        with patch.object(record.subprocess, 'check_output', return_value='output\n') as pactl:
            silent = record.command('video.mkv', 'Main', '', False, False)
            pactl.assert_not_called()
            self.assertIn('--no-dmabuf', silent)
            self.assertNotIn('-g', silent)
            self.assertFalse(any(arg.startswith('--audio') for arg in silent))
            args = record.command('video.mkv', 'Main', '0,0 80x80', True, False)
            self.assertIn('--audio=output.monitor', args)
            self.assertEqual(args[args.index('-g') + 1], '0,0 80x80')
        with patch.object(record.subprocess, 'check_output', return_value='alsa_input.mic\n'):
            mic_only = record.command('video.mkv', 'Main', '', False, True)
            self.assertIn('--audio=alsa_input.mic', mic_only)
        # Never treat a sink monitor as a physical microphone.
        with patch.object(record.subprocess, 'check_output', return_value='output.monitor\n'):
            self.assertIsNone(record.default_microphone())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_STATE_HOME=tmp):
            self.assertEqual(record.load_prefs(), {'audio': True, 'mic': True})
            record.save_prefs(audio=True, mic=False)
            self.assertEqual(record.load_prefs(), {'audio': True, 'mic': False})

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg needed')
    def test_merge_mic_combines_system_audio_and_microphone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vid = root / 'rec.mkv'
            mic = root / 'mic.flac'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=1',
                            '-f', 'lavfi', '-i', 'sine=f=440:d=1', '-c:v', 'libx264', '-c:a', 'aac', str(vid)], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=880:d=1',
                            '-ac', '2', '-ar', '48000', '-c:a', 'flac', str(mic)], check=True)
            self.assertTrue(record.merge_mic(vid, mic))
            self.assertFalse(mic.exists())
            probed = media.probe(vid)
            self.assertTrue(probed.audio)
            self.assertEqual((probed.width, probed.height), (320, 240))

    def test_videos_falls_back_to_home_videos_when_xdg_returns_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            with patch.object(record.Path, 'home', return_value=fake_home), \
                 patch.object(record.subprocess, 'check_output', return_value=str(fake_home) + '\n'):
                target = record.videos('Recordings')
                self.assertEqual(target, fake_home / 'Videos' / 'Recordings')
                self.assertTrue(target.is_dir())
            custom = fake_home / 'Media'
            with patch.object(record.Path, 'home', return_value=fake_home), \
                 patch.object(record.subprocess, 'check_output', return_value=str(custom) + '\n'):
                self.assertEqual(record.videos('Recordings'), custom / 'Recordings')

    def test_cancel_selection_and_stop_when_idle(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_RUNTIME_DIR=tmp), \
             patch.object(record.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '')), \
             patch.object(record.subprocess, 'Popen') as launch:
            record.toggle('stop')
            record.toggle('region')
            launch.assert_not_called()

    def test_hotkey_stop_waits_for_child_and_opens_finalized_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Replace every external program, including the editor, in a private PATH.
            (root / 'hyprctl').write_text('#!/bin/sh\necho \'[{"name":"Demo","focused":true}]\'\n')
            (root / 'xdg-user-dir').write_text('#!/bin/sh\necho "$XDG_RUNTIME_DIR"\n')
            (root / 'wf-recorder').write_text(f'#!{sys.executable}\n' + '''import signal,sys,pathlib
file = pathlib.Path(sys.argv[sys.argv.index('-f') + 1])
signal.signal(signal.SIGINT, lambda *_: file.write_bytes(b'finished'))
file.write_bytes(b'running')
signal.pause()
''')
            for path in root.iterdir():
                path.chmod(0o700)
            shutil.copy(ROOT / 'hypr/record.py', root)
            (root / 'clips.py').write_text("import sys,pathlib; f=pathlib.Path(sys.argv[1]); f.with_suffix('.opened').write_bytes(f.read_bytes())")
            env = dict(os.environ, XDG_RUNTIME_DIR=tmp, PATH=tmp)
            start = [sys.executable, str(root / 'record.py'), 'full']
            bar = json.loads((ROOT / 'waybar/config.jsonc').read_text())['custom/recording']
            def status():
                return subprocess.check_output(['sh', '-c', bar['exec']], text=True,
                                               env=dict(os.environ, XDG_RUNTIME_DIR=tmp)).strip()
            self.assertFalse(status())
            process = subprocess.Popen(start, env=env)
            try:
                for _ in range(100):
                    if list(root.glob('Recordings/*.mkv')) and status():
                        break
                    time.sleep(.02)
                self.assertIn('REC', status())
                subprocess.run(start, env=env, check=True, timeout=4)
                self.assertEqual(process.wait(timeout=4), 0)
                self.assertFalse(status())
                for _ in range(100):
                    if list(root.glob('Recordings/*.opened')):
                        break
                    time.sleep(.02)
                self.assertEqual(next(root.glob('Recordings/*.opened')).read_bytes(), b'finished')
            finally:
                if process.poll() is None:
                    subprocess.run(start[:-1] + ['stop'], env=env, timeout=4)
                    process.wait(timeout=4)


class VideoTests(unittest.TestCase):
    def test_crop_excludes_letterbox_and_supports_reverse_drag(self):
        video = media.Video(Path('v.mkv'), 1920, 1080, 4, False)
        size = (960, 600)
        self.assertEqual(media.crop_box(video, size, (960, 600), (0, 0)), (0, 0, 1920, 1080))
        self.assertEqual(media.crop_box(video, size, (400, 300), (20, 50)), (40, 40, 760, 500))
        self.assertIsNone(media.crop_box(video, size, (0, 0), (100, 25)))
        for start, end in ((1, 1), (-1, 4), (0, 5)):
            with self.assertRaises(ValueError):
                media.export_args(video, Path('copy.mp4'), start, end)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg needed')
    def test_real_trim_crop_audio_and_gif(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'Demo clip.mkv'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=30:d=2',
                            '-f', 'lavfi', '-i', 'sine=duration=2', '-c:v', 'libx264', '-c:a', 'aac', str(source)],
                           check=True, timeout=15)
            original = source.read_bytes()
            video = media.probe(source)
            for name in ('clip.mp4', 'silent.mp4', 'clip.gif'):
                out = Path(temp) / name
                args = media.export_args(video, out, .25, 1.25, (10, 10, 200, 150), name == 'silent.mp4')
                subprocess.run(args, check=True, timeout=15)
                result = media.probe(out)
                self.assertAlmostEqual(result.duration, 1, delta=.1)
                self.assertEqual((result.width, result.height), (200, 150))
                self.assertEqual(result.audio, name == 'clip.mp4')
            self.assertEqual(source.read_bytes(), original)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg needed')
    def test_ffmpeg_preview_decodes_non_black_frame_and_gst_check_guards_missing_demuxer(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'bright.mkv'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=orange:s=320x240:r=30:d=1',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(source)], check=True, timeout=15)
            video = media.probe(source)
            size = media.preview_size(video, max_width=160, max_height=120)
            self.assertEqual(size, (160, 120))
            buf = media.decode_frame(video, 0.2, size)
            self.assertIsNotNone(buf)
            self.assertEqual(len(buf), 160 * 120 * 4)
            # Orange frame has strong non-zero R/G channels (not a black screen).
            self.assertGreater(sum(buf[:400]), 10000)
            surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, *size)
            self.assertEqual((surf.get_width(), surf.get_height()), size)
            if clips.Gst is not None:
                clips.Gst.init(None)
                with patch.object(clips.Gst.ElementFactory, 'find', side_effect=lambda name: None if name == 'matroskademux' else Mock()):
                    self.assertFalse(clips.gst_supported(source))


if __name__ == '__main__':
    unittest.main()
