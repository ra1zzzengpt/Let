-- Each space owns ten numbered Hyprland workspaces. Derive both axes at
-- dispatch time, so external focus changes and config reloads need no state.
_G.homelet_workspace = function(axis, value, move)
  return function()
    local current = hl.get_active_workspace()
    if not current then return end
    local id = current.id
    if id < 1 or id > 100 then id = 1 end
    local space = math.floor((id - 1) / 10) + 1
    local slot = (id - 1) % 10 + 1
    if axis == "space" then
      space = value
    elseif axis == "slot" then
      slot = value
    elseif axis == "step" then
      slot = slot + value
    elseif axis == "cycle" then
      space = (space - 1 + value) % 10 + 1
    else
      return
    end
    if slot < 1 or slot > 10 or space < 1 or space > 10 then return end
    local target = (space - 1) * 10 + slot
    if move then
      return hl.dispatch(hl.dsp.window.move({ workspace = target }))
    end
    return hl.dispatch(hl.dsp.focus({ workspace = target }))
  end
end

for i = 1, 10 do
  hl.bind("SUPER + CTRL + " .. i % 10, homelet_workspace("space", i))
  hl.bind("SUPER + CTRL + SHIFT + " .. i % 10, homelet_workspace("space", i, true))
end
hl.bind("SUPER + CTRL + mouse_down", homelet_workspace("cycle", 1))
hl.bind("SUPER + CTRL + mouse_up", homelet_workspace("cycle", -1))
