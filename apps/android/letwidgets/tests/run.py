#!/usr/bin/env python3
"""Run calendar, photo and notification mode tests without Android or network access."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('builder', root/'build.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
jdk = builder.java_home()
with tempfile.TemporaryDirectory(prefix='devwidgets-tests-') as out:
    subprocess.run([str(jdk/'bin/javac'), '--release', '8', '-encoding', 'UTF-8', '-d', out,
        *[str(root/'app/src/main/java/local/monochrome/widget'/name) for name in ('Contributions.java', 'Streak.java', 'MaterialShape.java', 'UserConfig.java', 'WeatherModel.java', 'ClockGeometry.java', 'ClockStyle.java', 'WeatherLayout.java', 'StopwatchState.java')],
        str(root/'tests/ClockStyleTest.java'),
        str(root/'tests/PixelWidgetsTest.java'),
        str(root/'tests/UserConfigTest.java'),
        str(root/'tests/WeatherModelTest.java'),
        str(root/'tests/WeatherLayoutTest.java'),
        str(root/'tests/StreakTest.java'),
        str(root/'tests/MaterialShapeTest.java'),
        str(root/'tests/ContributionsTest.java')], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.PixelWidgetsTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.ClockStyleTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.ContributionsTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.UserConfigTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.WeatherModelTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.WeatherLayoutTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.StreakTest'], check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.MaterialShapeTest'], check=True)
    subprocess.run([str(jdk/'bin/javac'), '--release', '8', '-encoding', 'UTF-8', '-d', out,
        *[str(root/'app/src/main/java/local/monochrome/widget'/name) for name in ('UserConfig.java','AppSettings.java')],
        *map(str,(root/'tests/settings').rglob('*.java'))],check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.AppSettingsTest'],check=True)
    subprocess.run([str(jdk/'bin/javac'), '--release', '8', '-encoding', 'UTF-8', '-d', out,
        *[str(root/'app/src/main/java/local/monochrome/widget'/name) for name in ('PhotoStore.java','PhotoRotation.java','PhotoArchive.java')],
        *map(str,(root/'tests/photos').rglob('*.java'))],check=True)
    with tempfile.TemporaryDirectory(prefix='devwidgets-photos-') as album:
        subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.PhotoTest',album],check=True)

    subprocess.run([str(jdk/'bin/javac'), '--release', '8', '-encoding', 'UTF-8', '-d', out,
        str(root/'app/src/main/java/local/monochrome/widget/ModeController.java'),
        *map(str,(root/'tests/modes').rglob('*.java'))],check=True)
    subprocess.run([str(jdk/'bin/java'), '-cp', out, 'local.monochrome.widget.NotificationModeTest'],check=True)
