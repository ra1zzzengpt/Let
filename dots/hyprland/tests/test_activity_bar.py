#!/usr/bin/env python3
"""Unit tests for the Waybar App Activity bar module."""
import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/waybar'))
import activity_bar
import app_activity


class ActivityBarTests(unittest.TestCase):
    def test_format_today(self):
        self.assertEqual(activity_bar.format_today(0), '0m')
        self.assertEqual(activity_bar.format_today(59), '0m')
        self.assertEqual(activity_bar.format_today(42 * 60), '42m')
        self.assertEqual(activity_bar.format_today(3 * 3600), '3h')
        self.assertEqual(activity_bar.format_today(3 * 3600 + 5 * 60), '3h 05m')

    def test_bar_payload_reads_today_and_respects_pause(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'activity.sqlite3'
            with patch.object(app_activity, 'DB', db):
                day = dt.date(2026, 12, 24)
                empty = activity_bar.bar_payload(day)
                self.assertEqual(empty['text'], f'{activity_bar.ICON} 0m')
                self.assertEqual(empty['class'], 'active')

                with app_activity.connect(initialize=True) as conn:
                    conn.execute('INSERT INTO usage VALUES (?,?,?,?)', (day.isoformat(), 10, 'CLion', 7500.0))
                    conn.execute('INSERT INTO usage VALUES (?,?,?,?)', (day.isoformat(), 11, 'Zen <Browser>', 1800.0))

                live = activity_bar.bar_payload(day)
                self.assertEqual(live['text'], f'{activity_bar.ICON} 2h 35m')
                self.assertEqual(live['class'], 'active')
                self.assertIn('CLion', live['tooltip'])
                self.assertIn('Zen &lt;Browser&gt;', live['tooltip'])

                app_activity.configure('pause')
                paused = activity_bar.bar_payload(day)
                self.assertEqual(paused['class'], 'paused')
                self.assertIn('paused', paused['tooltip'])


if __name__ == '__main__':
    unittest.main()
