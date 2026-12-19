-- The Waybar reader grants a short lease while unlocked. Only an integer
-- crosses the compositor boundary; never inspect a keycode or event time.
local runtime, session = os.getenv('XDG_RUNTIME_DIR'), os.getenv('HYPRLAND_INSTANCE_SIGNATURE')
if not runtime or not session or not hl.timer then return end
-- The installer can inherit a live session signature, but verification has
-- no compositor event loop. Do not start a timer or touch the live counter.
local process = io.open('/proc/self/cmdline', 'rb')
local command = process and process:read('*a') or ''
if process then process:close() end
if command:find('--verify-config', 1, true) then return end
local base = runtime .. '/hypr/' .. session .. '/let-keys'
local function read(path)
  local file = io.open(path, 'r')
  if not file then return end
  local line = file:read('*l')
  file:close()
  return line
end
local lease, total, pending, ready = nil, 0, 0, false
local function tick()
  local line = read(base .. '.lease') or ''
  local id, expiry = line:match('^(%x+) (%d+)$')
  if not expiry or tonumber(expiry) < os.time() then id = nil end
  if id ~= lease then
    lease, pending, total, ready = id, 0, 0, false
    if id then
      local previous = read(base .. '.count') or ''
      total = tonumber(previous:match('^' .. id .. ' (%d+)$')) or 0
    end
  end
  if lease and (pending > 0 or not ready) then
    local file = io.open(base .. '.tmp', 'w')
    if not file then return end
    file:write(lease, ' ', total + pending, '\n')
    file:close()
    if os.rename(base .. '.tmp', base .. '.count') then total, pending, ready = total + pending, 0, true end
  end
end
local ok = pcall(hl.on, 'input.keyboard.key', function(_, _, state)
  if lease and state == 1 then pending = pending + 1 end
end)
if ok then
  tick()
  local clock = hl.timer(tick, {timeout = 1000, type = 'repeat'})
  hl.on('config.unload', function() clock:set_enabled(false); tick() end)
end
