-- Runs the code that never runs in a normal game: pokes RAM right before the rare condition is tested, once each, and logs
-- the first time every rare address is executed. Load it together with bot.lua (run_lua, keep=true), then run_frames.
-- The unused sound commands are tried with a song of our own, fed to the CPU in place of SongBee.
-- Addresses: src/, src/ram.inc.
-- $D66F needs a two-player game (bot option), $E8DF a dual ship: they were reached in a second run with two players, where
-- $E8D5 also got shipState = 1 and a second ship at x + 14. $CA5A, $CD18, $D560 and $DEA1 cannot be reached.
local M, C = emu.memType.nesInternalRam, emu.memType.nesMemory
local function r(a) return emu.read(a, M) end
local function w(a, v) emu.write(a, v, M) end
local frame, songFed = 0, false
emu.addEventCallback(function() frame = frame + 1 end, emu.eventType.endFrame)

local rare = {0xC3B4, 0xC3C9, 0xCA5A, 0xCB77, 0xCBAD, 0xCD18, 0xCDB1, 0xCDFE, 0xCEF8, 0xD560, 0xD66F, 0xD828, 0xD9EC, 0xDEA1,
              0xE428, 0xE4D5, 0xE4F6, 0xE513, 0xE8BD, 0xE8DF, 0xE9A1, 0xED10, 0xED22, 0xED68, 0xED6B, 0xED7C, 0xED80, 0xED83, 0xED85}
local seen = {}
for _, a in ipairs(rare) do
  emu.addMemoryCallback(function()
    if not seen[a] then
      seen[a] = true
      emu.log(string.format("f%d $%04X ran: stage %d ship state %d lives %d", frame, a, r(0x483), r(0x79), r(0x487)))
    end
  end, emu.callbackType.exec, a)
end

local function once(a, name, f, cond)
  local done = false
  emu.addMemoryCallback(function()
    if not done and frame > 600 and (not cond or cond()) then
      done = true
      emu.log(string.format("f%d poke at $%04X: %s", frame, a, name))
      f()
    end
  end, emu.callbackType.exec, a)
end
local function game() return r(0x62) == 1 end

once(0xCDA0, "stage 255 -> 256", function() w(0x483, 0xFF); w(0x480, 9); w(0x481, 9); w(0x482, 9) end, function() return game() and r(0x483) > 3 end)
once(0xCB8A, "display of the ships in reserve at 0", function() w(0x484, 0); w(0x485, 0) end, game)
once(0xCB6B, "nine ships in reserve", function() w(0x487, 9) end, game)
once(0xCBA8, "255 ships in reserve", function() w(0x487, 0xFF) end, game)
once(0xCBB2, "back to 3 ships", function() w(0x487, 3) end, function() return r(0x487) > 200 end)
once(0xCDF8, "Select while the logo flashes", function() w(0x49, 3) end)
once(0xCEF0, "ship lost while the captured one attacks alone", function() w(0x79, 7) end, game)
once(0xCEFC, "back to a single ship", function() w(0x79, 0) end, function() return r(0x79) == 7 end)
once(0xD667, "bosses in the colours of hit ones", function() w(0x496, 1) end, game)
once(0xD820, "challenging stage 256", function() w(0x78, 0xFF) end, game)
local saved
once(0xD9DC, "transformation without bees and butterflies", function()
  saved = {}
  for a = 0x410, 0x44F do saved[a] = r(a); w(a, 0) end
end, game)
emu.addMemoryCallback(function()
  if saved then for a, v in pairs(saved) do w(a, v) end; saved = nil end
end, emu.callbackType.exec, 0xD9EC)
once(0xE421, "the boss of the captured ship is where it was", function()
  for x = 0, 0xB0, 16 do if r(0x220 + x) < 0x80 and r(0x22B + x) == r(0x7D) then w(0x7E, x) end end
end, function()
  for x = 0, 0xB0, 16 do if r(0x220 + x) < 0x80 and r(0x22B + x) == r(0x7D) then return true end end
end)
once(0xE4CC, "docking from the left", function() w(0x203, 0x59 - 20) end)
once(0xE4E9, "second ship from the right", function() w(0x213, 0x67 + 10) end)
once(0xE509, "ship hit while docking", function() w(0x200, r(0x200) | 0x80) end)
once(0xE8B6, "ship hit by a boss that was not hit", function() w(0x210 + r(0x18), 2) end)
once(0xE8D5, "left half of the dual ship hit", function() w(0x101 + emu.getState()["cpu.sp"], 5) end, function() return r(0x79) == 1 end)
once(0xE992, "255 seconds in one stage", function() w(0x473, 59); w(0x474, 0xFF) end, game)

-- SongBee: control $BF; volume 5, sweep $7F, exit2, exit3, nth1-3 (n = 2: they jump in the second round), three rounds
local song = {0xEB, 0x05, 0xEC, 0x7F}
for c = 0xF4, 0xF8 do
  song[#song + 1] = c; song[#song + 1] = 2; song[#song + 1] = 4 + #song + 1
end
for _, b in ipairs({0x60 + 4, 0x10, 0xF3, 3, 0, 0xF9, 4, 0xE8}) do song[#song + 1] = b end
song[#song - 3] = 4 + #song - 1                          -- exit1 -> end
emu.addMemoryCallback(function(a, v)
  if frame > 600 and frame < 9000 then
    if not songFed then songFed = true; emu.log("f" .. frame .. " song with the unused commands") end
    return song[a - 0xF045 + 1]
  end
end, emu.callbackType.read, 0xF045, 0xF045 + #song - 1)
for _, b in ipairs({0x1E, 0x1F}) do                       -- the note of that song: control and sweep of its record
  local n = 0
  emu.addMemoryCallback(function()
    if frame > 600 and frame < 9000 and r(0x580 + b) == 2 and n < 3 and frame % 4 == 0 then
      n = n + 1
      local s = {}
      for k = 0, 7 do s[#s + 1] = string.format("%02X", r(0x5B0 + b * 8 + k)) end
      emu.log("track " .. b .. ": " .. table.concat(s, " ") .. " exit " .. r(0xB7) .. r(0xB8) .. r(0xB9) .. " nth " .. r(0xBA) .. r(0xBB) .. r(0xBC))
    end
  end, emu.callbackType.exec, 0xEBCD)
end
