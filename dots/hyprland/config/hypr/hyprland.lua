require("config/settings")
require("config/keybinds")
require("material/bindings")
local finish_displays = require("material/display_settings")
-- Generic fallback for external displays. Host overrides are kept out of Git.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
local host = (os.getenv("XDG_CONFIG_HOME") or os.getenv("HOME") .. "/.config") .. "/hypr/host.lua"
local f = io.open(host, "r")
if f then f:close(); dofile(host) end
finish_displays()
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
hl.on("hyprland.start", function()
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/settings.py" --install-launcher]])
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/wallpaper.py"]])
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/widgets.py"]])
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/dock.py"]])
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/quick_actions.py"]])
  hl.exec_cmd("waybar")
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/workspaces.py"]])
  hl.exec_cmd("mako")
  hl.exec_cmd("hypridle")
  hl.exec_cmd([[bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/clipboard.sh" watch]])
  hl.exec_cmd("systemctl --user start hyprpolkitagent.service")
end)

-- Start the single locked watcher after live configuration reloads as well.
local process = io.open("/proc/self/cmdline", "rb")
local command = process and process:read("*a") or ""
if process then process:close() end
if not command:find("--verify-config", 1, true) then
  hl.on("config.reloaded", function()
    hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/wallpaper.py"]])
  hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/widgets.py"]])
    hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/dock.py"]])
    hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/quick_actions.py"]])
    hl.exec_cmd([[python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/workspaces.py"]])
    hl.exec_cmd([[bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/clipboard.sh" watch]])
  end)
end
