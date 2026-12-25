"""Exercise the compositor, panel and session launcher without a live desktop."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

CONFIG = Path(__file__).resolve().parents[1] / 'config'
sys.path.insert(0, str(CONFIG / 'waybar'))
import workspace_overview as overview
import workspace_session as session
import workspaces as ws


class SpacesTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('lua'), 'Lua not installed')
    def test_stock_keys_gestures_and_waybar(self):
        config = json.loads((CONFIG / 'waybar/config.jsonc').read_text())
        script = '''
local active, result = 13, nil
local keys, gestures = {}, {}
local function ignore() end
hl = {
  get_active_workspace = function() return {id = active} end,
  dispatch = function(value) result = value end,
  bind = function(key, action) keys[key] = action end,
  gesture = function(spec) gestures[spec.direction] = spec.action end,
  dsp = {
    focus = function(spec) return spec.workspace end,
    exec_cmd = ignore,
    window = { move = function(spec) return -(spec.workspace or 0) end,
               drag = ignore, resize = ignore, close = ignore, fullscreen = ignore, float = ignore },
  },
}
require('config/keybinds')
local function check(action, target)
  result = nil
  action()
  assert(result == target)
end
check(keys['SUPER + 1'], 11)
check(keys['SUPER + SHIFT + 0'], -20)
check(keys['SUPER + CTRL + 1'], 3)
check(keys['SUPER + CTRL + SHIFT + 0'], -93)
check(gestures.left, 14)
active = 20
check(gestures.left, nil)
active = 11
check(gestures.right, nil)
active = 100
check(keys['SUPER + CTRL + mouse_down'], 10)
'''
        for index in range(1, 11):
            button = config[f'custom/ws{index}']
            self.assertEqual(button['signal'], 10 + index)
            expr = button['on-click'].removeprefix("hyprctl eval '").removesuffix("'")
            script += f'check(function() {expr} end, {90 + index})\n'
        subprocess.run(['lua', '-'], input=script, cwd=CONFIG/'hypr', text=True, timeout=5, check=True)

    def test_panel_publishes_only_local_slots_and_names(self):
        clients = [{'class': 'code', 'workspace': {'id': 2}}, {'class': 'kitty', 'workspace': {'id': 12}}]
        bar = Mock()
        ws.publish_space(bar, 12, clients, 'mixed', None, {2: 'Foreign', 12: 'Local'}, True, False)
        pills = dict(call.args for call in bar.publish.call_args_list)
        self.assertEqual(set(pills), set(range(11)))
        self.assertIn('Space 2', pills[0]['tooltip'])
        self.assertEqual(pills[2]['text'], '2  ')
        self.assertIn('Local', pills[2]['tooltip'])
        self.assertNotIn('Foreign', str(pills))
        bar.reset_mock()
        ws.publish_space(bar, 100, [], 'numbers', None, {}, False, False)
        self.assertEqual(bar.publish.call_args.args[0], 10)
        self.assertEqual(bar.publish.call_args.args[1]['text'], '0')

    def test_overview_move_uses_selected_space_and_original_address(self):
        ui = overview.Overview.__new__(overview.Overview)
        ui.offset = 90
        ui.focused = ('0xabc', 'Editor')
        ui.run = lambda action, *_: action()
        with patch.object(overview, 'dispatch') as dispatch:
            ui.choose(10, move=True)
            dispatch.assert_called_once_with(100, '0xabc')

    def test_dev_session_does_not_collect_windows_from_other_spaces(self):
        app, = session.parse_apps({'apps': [{'name': 'Kitty', 'workspace': 4}]})
        windows = [{'class': 'kitty', 'workspace': {'id': n}, 'address': hex(n)} for n in (1, 11, 21)]
        with patch.object(session, 'APPS', (app,)), patch.object(session, 'hypr', return_value='{"id": 12}'), \
             patch.object(session, 'clients', return_value=windows), patch.object(session, 'move') as move:
            self.assertEqual(session.arrange(), [])
            move.assert_called_once_with(session.replace(app, workspace=14), windows[1])


if __name__ == '__main__':
    unittest.main()
