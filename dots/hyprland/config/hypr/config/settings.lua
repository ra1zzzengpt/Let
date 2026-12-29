-- Material motion: set false to disable transitions.
local fastAnimations = true

hl.config({
  general = {
    layout = "dwindle", border_size = 2,
    -- Keep the same tiling layout with a little breathing room.
    gaps_in = 4, gaps_out = 8, float_gaps = 8, resize_on_border = true,
    col = { active_border = "rgb(bfbfbf)", inactive_border = "rgb(454545)" },
  },
  decoration = {
    rounding = 18, active_opacity = 1, inactive_opacity = 1, fullscreen_opacity = 1,
    blur = { enabled = false },
    shadow = { enabled = true, range = 16, render_power = 3, color = "rgba(00000030)" },
  },
  animations = { enabled = fastAnimations },
  input = {
    kb_layout = "us,ru", kb_options = "grp:win_space_toggle", accel_profile = "flat",
    touchpad = { natural_scroll = true, tap_to_click = true,
      disable_while_typing = false },
  },
  misc = {
    font_family = "Google Sans", disable_hyprland_logo = true,
    disable_splash_rendering = true, background_color = "rgb(131313)",
    focus_on_activate = false,
  },
})

-- Short eased transitions: responsive on a 120 Hz display without continuous effects.
if fastAnimations then
  hl.curve("materialOut", { type = "bezier", points = { {0.16, 1.0}, {0.3, 1.0} } })
  hl.curve("materialIn", { type = "bezier", points = { {0.4, 0.0}, {1.0, 1.0} } })
  hl.curve("panelEase", { type = "bezier", points = { {0.2, 0.0}, {0.0, 1.0} } })
  hl.animation({ leaf = "global", enabled = true, speed = 2.5, bezier = "materialOut" })
  hl.animation({ leaf = "windowsIn", enabled = true, speed = 4.0, bezier = "materialOut", style = "popin 86%" })
  hl.animation({ leaf = "windowsOut", enabled = true, speed = 2.5, bezier = "materialIn", style = "popin 92%" })
  hl.animation({ leaf = "windowsMove", enabled = true, speed = 4.0, bezier = "materialOut" })
  hl.animation({ leaf = "workspaces", enabled = true, speed = 3.5, bezier = "materialOut", style = "slide 18%" })
  -- Only the incoming workspace slides in. The outgoing workspace is dropped at
  -- once; otherwise its windows stay rendered for the whole transition and look
  -- like the old window lagging behind on the new workspace.
  hl.animation({ leaf = "workspacesOut", enabled = false })
  hl.animation({ leaf = "fade", enabled = true, speed = 2.0, bezier = "materialOut" })
  hl.animation({ leaf = "border", enabled = true, speed = 3.0, bezier = "materialOut" })
  hl.animation({ leaf = "fadeIn", enabled = true, speed = 3.5, bezier = "materialOut" })
  hl.animation({ leaf = "fadeOut", enabled = true, speed = 2.0, bezier = "materialIn" })
  hl.animation({ leaf = "layersIn", enabled = true, speed = 3.5, bezier = "panelEase", style = "slide" })
  hl.animation({ leaf = "layersOut", enabled = true, speed = 2.0, bezier = "materialIn", style = "fade" })
  hl.animation({ leaf = "fadeLayersIn", enabled = true, speed = 3.5, bezier = "panelEase" })
  hl.animation({ leaf = "fadeLayersOut", enabled = true, speed = 2.0, bezier = "materialIn" })
  hl.animation({ leaf = "fadeSwitch", enabled = true, speed = 3.0, bezier = "materialOut" })
  hl.animation({ leaf = "layers", enabled = true, speed = 2.5, bezier = "materialOut", style = "fade" })
end
hl.layer_rule({ name = "homelet-popup-motion", match = { namespace = "minimal-popup|notifications" }, animation = "slide top" })
hl.layer_rule({ name = "homelet-vibe-motion", match = { namespace = "^homelet-vibe$" }, animation = "fade" })
hl.layer_rule({ name = "homelet-wallpaper-stable", match = { namespace = "homelet-wallpaper" }, no_anim = true })
hl.layer_rule({ name = "homelet-picker-motion", match = { namespace = "homelet-wallpaper-picker" }, animation = "slide bottom" })

-- Palette overrides never change personal monitor or input settings.
pcall(require, "material/colors")

hl.layer_rule({ name = "homelet-widgets-stable", match = { namespace = "homelet-desktop-widgets" }, no_anim = true })
hl.layer_rule({ name = "homelet-widget-editor-motion", match = { namespace = "homelet-widget-editor" }, animation = "fade" })

-- Basic options changed in Let Settings -> System. The file lives in the
-- user's state directory, so managed configuration stays untouched.
local homelet_state = os.getenv("XDG_STATE_HOME")
if not homelet_state or homelet_state == "" then
  homelet_state = (os.getenv("HOME") or "") .. "/.local/state"
end
local system_file = io.open(homelet_state .. "/homelet/system.lua", "r")
if system_file then
  system_file:close()
  dofile(homelet_state .. "/homelet/system.lua")
end

-- System drawer motion is handled by the compositor, not GTK frame repainting.
hl.layer_rule({ name = "homelet-system-drawer", match = { namespace = "^homelet-system-panel$" }, animation = "slide right" })
hl.layer_rule({ name = "homelet-ai-drawer", match = { namespace = "^homelet-ai-panel$" }, animation = "slide left" })

hl.layer_rule({ name = "homelet-launcher-motion", match = { namespace = "^(launcher|homelet-launcher)$" }, animation = "slide bottom" })
