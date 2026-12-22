-- Playing bot for the MesenCE MCP tools: load_rom, load_cdl, get_cpu_state (starts the CDL), run_lua with keep=true,
-- run_frames, save_cdl. It starts games by itself, shoots at the nearest enemy, dodges bullets and lets a boss capture
-- the ship. It only presses buttons, unless one of the cheats is switched on.
-- Options live in unused RAM, so write_memory (NesInternalRam) changes them while the bot plays: $06F0-$06F5 =
--   two players, invincible (sets the flag invincible, which the game reads but never writes), refill lives,
--   stages to skip at the start of each stage, let a boss capture the ship when there is a spare one, do nothing
local OPT = 0x6F0
local M = emu.memType.nesInternalRam
local ENEMY = 0x220             -- addresses: tools/labels/ram.txt
local f, last, stage = 0, "", -1
local function r(a) return emu.read(a, M) end
local function w(a, v) emu.write(a, v, M) end
local opt = {0, 0, 0, 0, 1, 0, 0x5A}                      -- the last byte is a mark: the game clears the RAM after a game
local function on(n) return opt[n + 1] ~= 0 end
local function options()
  local lost = r(OPT + 6) ~= 0x5A
  for n = 1, 7 do if lost then w(OPT + n - 1, opt[n]) else opt[n] = r(OPT + n - 1) end end
end

emu.addEventCallback(function()
  f = f + 1
  options()
  local p = {a=false, b=false, select=false, start=false, up=false, down=false, left=false, right=false}
  local s
  if r(0x62) == 0 then                                  -- title or demo
    local c = f % 120
    p.select = on(0) and r(0xDF) == 1 and c >= 40 and c < 44
    p.start = c >= 80 and c < 84 and (not on(0) or r(0xDF) == 2)
    s = "title/demo"
  else
    w(0x5C, opt[2])
    if on(2) and r(0x487) < 2 then w(0x487, 3) end
    if on(3) and r(0x483) ~= stage and r(0x494) > 30 then
      stage = r(0x483) + opt[4]
      w(0x483, stage); w(0x480, stage // 100 % 10); w(0x481, stage // 10 % 10); w(0x482, stage % 10)
      w(0x472, math.min(r(0x472) + opt[4], 0x13)); w(0x78, (r(0x78) + 1) & 0xF7)
    end
    local x, best, bestD, danger = r(0x203), nil, 999, 0
    local hold = false
    for a = ENEMY, 0x2D0, 0x10 do                       -- flying enemies
      if r(a) < 0x80 then
        local d = math.abs(r(a + 3) - x) + (r(a + 2) > 0xB0 and 60 or 0)
        if d < bestD then best, bestD = r(a + 3), d end
        if not on(1) and r(a + 2) > 0x98 and math.abs(r(a + 3) - x) < 22 then danger = r(a + 3) - x + 0.5 end
      end
    end
    if not best then                                    -- formation: any enemy left
      for slot = 0, 0x49 do
        if slot % 16 < 10 and r(0x400 + slot) ~= 0 then best = 0x18 + (slot % 16) * 0x10; break end
      end
    end
    if not on(1) then
      for a = 0x90, 0xAC, 4 do                          -- bullets
        if r(a) < 0x80 and r(a + 1) > 0x88 and math.abs(r(a + 2) - x) < 14 then danger = r(a + 2) - x + 0.5 end
      end
    end
    if on(4) and r(0x79) == 0 and r(0x487) > 0 then     -- do not shoot at a boss that comes for the ship
      for a = ENEMY, 0x2D0, 0x10 do
        if r(a) < 0x80 and r(a + 5) == 0x21 then hold = true; best = r(a + 3) end
      end
      if r(0x54) ~= 0 and r(0x54) < 4 then best = r(0x58); danger = 0; hold = true end
    end
    if not on(5) then
      if danger ~= 0 then
        if (danger > 0 and x > 16) or x > 176 then p.left = true else p.right = true end
      elseif best and math.abs(best - x) > 3 then
        if best < x then p.left = true else p.right = true end
      end
      p.a = f % 4 < 2 and not hold
    end
    s = string.format("P%d stage %d lives %d/%d ship %d captive %02X beam %d", r(0x61), r(0x483), r(0x487), r(0x387),
                      r(0x79), r(0x7C), r(0x54))
  end
  emu.setInput(p, 0)
  emu.setInput(p, 1)
  if s ~= last then
    emu.log("f" .. f .. " " .. s); last = s
  end
end, emu.eventType.inputPolled)
