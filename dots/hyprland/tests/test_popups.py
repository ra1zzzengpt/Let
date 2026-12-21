#!/usr/bin/env python3
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import cairo
import popups

WAYBAR=Path(__file__).resolve().parents[1]/'config/waybar'

class BrightnessTest(unittest.TestCase):
    def test_reads_first_backlight_device_and_percent(self):
        with patch.object(popups,'command',return_value='intel_backlight,backlight,456,100%,456\n'):
            self.assertEqual(popups.backlight(),('intel_backlight',100))
        with patch.object(popups,'command',return_value='intel_backlight,backlight,91,20%,456\n'):
            self.assertEqual(popups.backlight(),('intel_backlight',20))

    def test_rejects_missing_or_malformed_output(self):
        for output in ['','\n','intel_backlight,backlight\n']:
            with patch.object(popups,'command',return_value=output):
                with self.assertRaises(ValueError):popups.backlight()

    def test_percent_is_clamped_above_zero(self):
        with patch.object(popups,'command',return_value='intel_backlight,backlight,0,0%,456\n'):
            self.assertEqual(popups.backlight()[1],1)

    def test_brightness_is_a_command_line_mode(self):
        source=(WAYBAR/'popups.py').read_text()
        self.assertTrue(callable(popups.Popup.brightness))
        self.assertIn('"volume", "brightness", "power"',source)

    def test_backlight_module_opens_the_popup(self):
        config=(WAYBAR/'config.jsonc').read_text()
        self.assertIn('popups.py\\" brightness',config)

class PowerIconTest(unittest.TestCase):
    palette=('Monochrome','#1f1f1f','#2d2d2d','#c5c5c5','#e3e3e3','#c6c6c6')

    def test_settings_style_badges_paint_every_action(self):
        for kind in ('settings','lock','reboot','power','cancel'):
            surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,64,64)
            cr=cairo.Context(surface)
            self.assertFalse(popups.power_badge(cr,kind,64,self.palette))
            surface.flush()
            row=bytes(surface.get_data())
            pixels={row[index:index+4] for index in range(0,surface.get_stride()*64,4)}
            self.assertGreater(len(pixels),1,kind)

    def test_power_rows_use_icon_buttons(self):
        source=(WAYBAR/'popups.py').read_text()
        self.assertIn("('Lock','lock','lock'),('Restart','reboot','reboot'),('Power off','poweroff','power')",source)
        self.assertIn('def power_button(self, label, callback, icon):',source)

class CalendarTest(unittest.TestCase):
    def test_sunday_first_grid_covers_whole_month(self):
        grid=popups.calendar_grid(2026,12)
        self.assertEqual(len(grid),6)
        self.assertTrue(all(len(week)==7 for week in grid))
        self.assertEqual(grid[0][0],dt.date(2026,11,29))
        self.assertEqual(grid[5][6],dt.date(2027,1,9))
        self.assertEqual(grid[0][6].isocalendar().week,49)

    def test_month_shift_wraps_years(self):
        self.assertEqual(popups.shift_month(2026,12,1),(2027,1))
        self.assertEqual(popups.shift_month(2026,1,-1),(2025,12))
        self.assertEqual(popups.shift_month(2026,6,-18),(2024,12))

    def test_calendar_is_drawn_on_shared_baselines(self):
        source=(WAYBAR/'popups.py').read_text()
        self.assertIn('MaterialCalendar(palettes.PALETTES[palettes.selected()])',source)
        self.assertNotIn('Gtk.Calendar()',source)

if __name__=='__main__':unittest.main()
