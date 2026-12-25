local mainMod = "SUPER"
local terminal = "kitty"

require("material/spaces")
hl.gesture({ fingers = 3, direction = "left", action = homelet_workspace("step", 1) })
hl.gesture({ fingers = 3, direction = "right", action = homelet_workspace("step", -1) })
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

hl.bind(mainMod .. " + SHIFT + Left", hl.dsp.window.resize({ x = -50, y = 0, relative = true }), { repeating = true })
hl.bind(mainMod .. " + SHIFT + Right", hl.dsp.window.resize({ x = 50, y = 0, relative = true }), { repeating = true })
hl.bind(mainMod .. " + SHIFT + Up", hl.dsp.window.resize({ x = 0, y = -50, relative = true }), { repeating = true })
hl.bind(mainMod .. " + SHIFT + Down", hl.dsp.window.resize({ x = 0, y = 50, relative = true }), { repeating = true })

hl.bind(mainMod .. " + CTRL + Left", hl.dsp.window.move({ direction = "l" }))
hl.bind(mainMod .. " + CTRL + Right", hl.dsp.window.move({ direction = "r" }))
hl.bind(mainMod .. " + CTRL + Up", hl.dsp.window.move({ direction = "u" }))
hl.bind(mainMod .. " + CTRL + Down", hl.dsp.window.move({ direction = "d" }))

hl.bind(mainMod .. " + Left", hl.dsp.focus({ direction = "left" }))
hl.bind(mainMod .. " + Right", hl.dsp.focus({ direction = "right" }))
hl.bind(mainMod .. " + Up", hl.dsp.focus({ direction = "up" }))
hl.bind(mainMod .. " + Down", hl.dsp.focus({ direction = "down" }))

hl.bind(mainMod .. " + Q", hl.dsp.window.close())
hl.bind(mainMod .. " + SHIFT + F", hl.dsp.window.fullscreen({ mode = "maximized" }))
hl.bind(mainMod .. " + ALT + F", hl.dsp.window.float({ action = "toggle" }))

hl.bind(mainMod .. " + T", hl.dsp.exec_cmd(terminal))
hl.bind(mainMod .. " + F", hl.dsp.exec_cmd("zen-browser"))
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd("nautilus"))
hl.bind(mainMod .. " + D", hl.dsp.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/launcher.py"]]))
hl.bind(mainMod .. " + C", hl.dsp.exec_cmd([[bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/clipboard.sh" menu]]))
hl.bind(mainMod .. " + R", hl.dsp.exec_cmd("hyprctl reload"))
hl.bind(mainMod .. " + CTRL + F", hl.dsp.window.fullscreen())
hl.bind(mainMod .. " + L", hl.dsp.exec_cmd("pidof hyprlock || bash \"${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/lock.sh\""))
hl.bind("XF86PowerOff", hl.dsp.exec_cmd("pidof hyprlock || bash \"${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/lock.sh\""))
for i = 1, 10 do
  hl.bind(mainMod .. " + " .. i % 10, homelet_workspace("slot", i))
  hl.bind(mainMod .. " + SHIFT + " .. i % 10, homelet_workspace("slot", i, true))
end
local media = {
  XF86AudioRaiseVolume = "wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+",
  XF86AudioLowerVolume = "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-",
  XF86MonBrightnessUp = "brightnessctl -n2 set +5%",
  XF86MonBrightnessDown = "brightnessctl -n2 set 5%-",
}
for key, command in pairs(media) do
  hl.bind(key, hl.dsp.exec_cmd(command), { locked = true, repeating = true })
end
local media_once = {
  XF86AudioMute = "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle",
  XF86AudioMicMute = "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle",
  XF86AudioPlay = "playerctl play-pause", XF86AudioPause = "playerctl play-pause",
  XF86AudioNext = "playerctl next", XF86AudioPrev = "playerctl previous",
}
for key, command in pairs(media_once) do
  hl.bind(key, hl.dsp.exec_cmd(command), { locked = true })
end
-- Only copy successful captures; cancellation leaves the clipboard untouched.
hl.bind("Print", hl.dsp.exec_cmd([[bash -o pipefail -c 'area=$(slurp) || exit; tmp=$(mktemp) || exit; trap "rm -f $tmp" EXIT; grim -g "$area" "$tmp" && wl-copy --type image/png < "$tmp"']]))
hl.bind("SUPER + Print", hl.dsp.exec_cmd([[bash -o pipefail -c 'tmp=$(mktemp) || exit; trap "rm -f $tmp" EXIT; grim "$tmp" && wl-copy --type image/png < "$tmp"']]))

-- Annotate a selected region or all outputs with the installed Satty editor.
hl.bind("SHIFT + Print", hl.dsp.exec_cmd([[bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/screenshot.sh" region]]))
hl.bind("SUPER + SHIFT + Print", hl.dsp.exec_cmd([[bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/screenshot.sh" full]]))
