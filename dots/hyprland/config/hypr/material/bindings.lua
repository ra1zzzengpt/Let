require("material/key_count")
hl.bind("SUPER + W", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/wallpaper_picker.py"]]))
hl.bind("SUPER + SHIFT + W", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" themes]]))
hl.bind("SUPER + Tab", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" workspaces]]))
hl.bind("SUPER + V", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" vibe]]))
hl.bind("SUPER + X", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" translator]]))
hl.bind("SUPER + M", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" map]]))
hl.bind("SUPER + Z", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" ai]]))
hl.bind("SUPER + I", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/settings.py"]]))
hl.bind("SUPER + N", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/quick_actions.py" toggle]]))
hl.bind("SUPER + SHIFT + S", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/screenshot_studio.py"]]))

-- Press a capture shortcut again to stop and edit.
hl.bind("CTRL + Print", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/record.py" region]]))
hl.bind("SUPER + CTRL + Print", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/record.py" full]]))
hl.bind("SUPER + SHIFT + R", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/record.py" full]]))
hl.bind("CTRL + SHIFT + Print", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/clips.py"]]))

-- Shortcuts created in Let Settings -> Keybinds. Let writes this file
-- in the user's state directory, outside the managed config tree.
local state = os.getenv("XDG_STATE_HOME")
if not state or state == "" then
  state = (os.getenv("HOME") or "") .. "/.local/state"
end
local custom = state .. "/homelet/keybinds.lua"
local file = io.open(custom, "r")
if file then
  file:close()
  dofile(custom)
end
