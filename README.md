# Galaga (J) - disassembly

Commented ca65 sources of *Galaga* (Namco, Famicom, 1985) that assemble byte for byte into *Galaga (J) [!].nes*
(NROM-128, 16 KB PRG + 8 KB CHR), with named routines, variables and constants, editable texts, songs and flight paths.
The same sources also build *Galaga - Demons of Death (U) [!].nes* and a 32 KB version with free space.

**No ROM and no graphics are included.** You need your own dump of the game; the graphics are extracted from it.

## Quick start

1. Install [cc65](https://cc65.github.io/) (`ca65` and `ld65`) and Python 3, both in PATH.
2. Copy your dump into this folder as `Galaga (J) [!].nes`
   (SHA-1 without the 16 byte header: `13854ef3982a19317b8ab96a6ca48db71192a20a`).
3. Extract the graphics and build:

```
python tools/extract_graphics.py   dump -> src/chr/*.chr, gfx/sheet_00.png
assemble.bat                       build game.nes; Linux, macOS: make
compare.bat                        build and compare with the dump: IDENTICAL; Linux, macOS: make check
```

`make` and `assemble.bat` extract the graphics themselves when they are missing. The same sources build three ROMs:

| ROM | Batch file | make | |
|---|---|---|---|
| `game.nes` | `assemble.bat` | `make` | Galaga (J), 16 KB PRG, no free space |
| `game32.nes` | `assemble.bat 32` | `make game32.nes` | the same game with 32 KB PRG (NROM-256): 13 KB free at `$8C89`, 3 KB at `$F371` |
| `game_u.nes` | `assemble.bat u` | `make game_u.nes`, `make check-u` | Galaga - Demons of Death (U), identical to its dump (SHA-1 without the header: `87e536b900db2976e6b3bd682a4d7ed88ac19dcd`) |

For work on the disassembly:

```
python tools/disasm.py --build     regenerate src/ and the graphics, assemble game.nes, compare with the dump
make test                          compare, label lint, relocation test, self-test
```

`src/` is generated from the ROM, the code/data log (`.cdl`) and the label files. Edit the label files, not `src/`.

## Editing texts, music and flight paths

```
python tools/edit_tool.py import   edit/*.txt -> src/prg/*.asm, then assemble.bat 32 (both: make edit)
python tools/edit_tool.py export   ROM -> edit/texts.txt, music.txt, paths.txt; --force restores the originals
```

The syntax is explained at the top of each file. `import` checks characters, places, lengths, labels and names and changes nothing
when there is a mistake. The 16 KB ROM is full, so longer data need the 32 KB version. The files change the J version; the title
screen of the U version has its own texts (`asm` lines in `rom.txt`).

The font has no J, K, Q, W, X and Z: their tiles are parts of the logo. New letters: draw them in `gfx/sheet_00.png`, keeping its
four palette indices, run `python tools/chr_tool.py png2chr`, then name the tile in `edit/texts.txt` (`char Ж = $80`).

`disasm.py` brings the original data back into `src/`, so run `import` after it. `compare.py` reports DIFFERENT as long as changed
data are in `src/`.

## Label files (`tools/labels`)

- `rom.txt`: `AAAA Name ; comment`, `code|data|words AAAA-BBBB`, `table AAAA-BBBB n`, `imm`, `note`, `module AAAA name`, and for
  this game:
  - `packets|rows|song|path AAAA-BBBB`: VRAM packets, VRAM rows of fixed length, a song, a flight path (`tools/formats.py`);
  - `nibbles AAAA-BBBB n macro`: rows of n bytes with two numbers each, printed as a macro of `src/macros.inc`;
  - `segment AAAA NAME`, `asm AAAA | line`: segments and `.ifdef` lines of the three versions (`src/version.inc`);
  - `alias AAAA-BBBB ZZ name [size]`: in this code range the RAM byte ZZ has another name. The game uses `$00-$3F` for
    different things in every routine. The narrowest range wins.
- `ram.txt`: `ADDR name [size] ; comment`
- `const.txt`: `NAME = EXPR [@variable]`, `enum`, `struct`, `array`, `use AAAA... EXPR` (operand of an instruction),
  `data AAAA EXPR, ...` (table bytes). Every expression is checked against the ROM.

The full lists are in the docstrings of `load_rom_labels` and `load_consts` in `tools/disasm.py`.

Other tools: `xref.py` (callers and RAM use of each routine), `chr_tool.py png2chr` (edited PNG -> CHR), `mesen/bot.lua`
(plays the game in the emulator to fill the code/data log), `mesen/forced.lua` (forces the rare cases, see Curiosities). `game.mlb` holds the labels for Mesen.

## Modules (`src/prg`)

| File | Content |
|---|---|
| boot | reset, main loop, NMI, switching between the main loop and the game task |
| vram, util | packets for the PPU; joypads, jump tables, random numbers, decimal counters, directions |
| sprites, stars | everything that is drawn with sprites; the star field |
| score, hud | points, extra ships; stage badges, ships in reserve |
| beam | tractor beam |
| game, screens | title, demo, game loop, two players, results; title and game screen |
| formation | the 40 places of the formation |
| waves | enemies that enter a stage, attacks from the formation |
| enemies | behaviours, flight path interpreter |
| shots, fighter, collision | shots and bullets; states of the ship; hits and points |
| difficulty | stage parameters |
| sound, music | sound engine; sound data |
| paths, texts, tables, wavedata, motion | data |

## How the game works

**Two tasks.** The main loop waits for NMI, runs the sound, reads the pads and then switches to the game task, which has its own
stack (`SwitchTask`). `WaitFrame` in the game code switches back, so the game can wait in the middle of any routine. After the
switch the main loop builds the sprites. While the game is paused, the game task is not called.

**Reset.** When `warmMark` is `$A5`, a reset keeps `$D0-$FF`: scores, high score and the menu.

**Two players.** `$70-$7F`, `$0210-$021F` and `$0400-$04BF` are swapped with their copies when the player changes.

**Enemies in the formation are background tiles**, not sprites. `formation` has a byte for each slot; the slot number is
`row * 16 + column`: bosses `$03-$06`, butterflies `$10-$29`, bees `$30-$49`. The formation sways while the enemies enter (phases 0-11), then
breathes (12-27). `PhaseRows`, `SlotTileOfs` and `SlotXTable` give the tiles and the exact x for each phase. Enemies that joined or
left are drawn at once through `slotQueue`, two per frame.

The four bosses share attribute bytes, but a boss that was hit has another palette. So the background shows the kind that is in the
majority, and the others are sprites (`bossDraw`, `bossSprites`).

**Flying enemies** (`struct Object`, 12 records) follow a path or a behaviour (`BEH_*`). There are 24 directions, 0 = up, clockwise,
and six speeds from 0 to 4 pixels per frame. Bit 7 of `Object::behaviour` mirrors a path.

**A stage** (`stagePhase`): the enemies enter in five waves, then attack. When `finalCount` or fewer are left, the last ones no longer return to
the formation. Bees and butterflies have a timer each, bosses one in seconds. A boss takes up to two butterflies along. Every second
boss tries the tractor beam, but only against a single ship. In some stages, when 5-10 enemies are left, one of them turns into three others
(`transformKind`).

**The captured ship** (`shipState`):

1. The beam catches the ship and pulls it up. If the boss is shot now, the ship falls back.
2. The boss takes it to the formation. If the boss is shot on the way, the ship falls back when it is still low (y >= `$80`); higher up it is lost
   and goes on to the top as in 4.
3. The next ship plays. Shooting the boss *while it flies* frees the ship: both dock and fire together.
4. Shooting the boss *in the formation* does not: the captured ship attacks alone and leaves. It comes back as the last enemy of the next
   normal stage and joins a boss again.

**Challenging stages** are 3, 7, 11 ... There are 8 patterns. Every hit gives 100 points as a bonus, 40 hits give 10000 instead. A complete group of
eight gives 1000 points in the first two challenging stages, then 1500 (two stages), 2000 (two stages) and 3000.

**Points**

| Enemy | In the formation | Flying |
|---|---|---|
| Bee | 50 | 100 |
| Butterfly | 80 | 160 |
| Boss | 150 | 400, with one escort 800, with two 1600 |
| Captured ship | | 1000 |

Extra ships: at 30000 and 70000 points, then every 70000.

**Difficulty.** A normal stage raises `rank`; after rank 19 the ranks 17-19 repeat. Challenging stages do not count.
Within a stage the attacks get faster after 48 and 96 seconds and with fewer enemies left.

## Data formats

**VRAM packets**: address (low, high), length, tiles. `vramQueue` holds the addresses of the packets, from `VRAM_BUFFER` on also packets
that are built in RAM. NMI writes them; with the screen off they are written at once.

**Ranks** (`RankParams`, 20 rows of 8 bytes, two parameters per byte, high half first): `enterPattern`, `allowMaxSpeed`, `extraSet`, `enterShots`, `beeRow`,
`butterflyRow`, `bossRow`, `diveShotsRow`, `attackSpeed`, `finalCount`, `transformKind`, `groupBonus`, `stageStarSpeed`, `beamSpeed`,
`fireMask`, one unused.

**Entering** (`EnterScript`): slot of the next enemy, 0 = an extra enemy that does not stay (only when `ExtraEnemies` has one for the wave), 1 = the captured ship,
`$FE` = end of a wave, `$FF` = end. The enemies use the two columns of a wave in turns: `EnterIntervals` has the frames before each one,
`EnterPaths` the path, `enterTypes` the type.

**Flight paths** (`Path*`):

| Byte | Meaning |
|---|---|
| `$00-$3F` | straight on, time in the low 6 bits |
| `$40-$7F`, `$80-$BF` | one direction (15 degrees) clockwise / counterclockwise, then fly that long |
| `$C0-$DF` | repeat the next step n times |
| `$E0-$ED` | commands `PCMD_*`: position, direction, speed, behaviour, return to the formation, continue with another path ... |

The time a step takes depends on the speed: `TurnSteps` has the units per frame, so a turn has the same shape at every speed.
Between the values of `TurnSteps` (one every 32 bytes) lies `MoveVectors`, the movement per frame in 1/16 pixel for every direction.

**Sound.** 39 sounds (`SND_*`). 1 in `sndRequest+n` starts sound n, 2 means it plays. A lower number has priority on its channel. The data start with
the channel and the values for APU registers 0, 1 and 3, for the noise channel also 2; then:

| Byte | Meaning |
|---|---|
| `$00-$5F` | note: pitch * 8 + octave, pitch 0 = A, octave 0 starts at 55 Hz |
| `$60` | no new note, only the length passes |
| `$61-$E7` | length of the following notes in frames + `$60` |
| `$E8-$F9` | commands `SCMD_*`: end, register values, loops with three sets of counters, jump |

Jump targets are offsets from the start of the song.

## The U version

*Galaga - Demons of Death (U)* has the same game code and the same graphics. The ROM is twice as big (NROM-256), but the lower bank holds only the
title screen: `DrawTitle`, `FlashTitle` and `TitlePalette` at `$BE00`, its texts (with the licence of Nintendo and Bandai, without the NAMCOT logo) and colours
at `$BF00`. The 89 bytes at `$D29C-$D2F4` are gone, everything from there to `$F83A` lies 89 bytes lower. The only other change: the text `PAUSE` has no space
at its end. All other differing bytes are addresses. `make check-u` proves it: the sources build this ROM, too.

## Curiosities

- From 1000000 points on, a small ship below the score stands for each million; from 7000000 on the text is `HERO n`.
- The panel has no badges for stage 200 and later, but the text `STAGE nnn`.
- `invincible` (`$5C`) is read by the collision check and never set: write 1 to it in the emulator and nothing can hit the ship.
- `FixedStars`: 14 of the 64 stars are two constellations that are always the same.
- `SongPerfect1` jumps into the data of the dive sound, and `SongResultEcho` is the start music with a delay.
- C# is out of tune: the period is `$0643`, exact would be `$064E`.
- The hidden text `COPYRIGHT NAMCO` is at `$1CF0` in the CHR ROM.
- Never used: `AimAtSlotX`, the 4 bytes after `FixedStars`, the paths `$1B-$1D` and `$1F` (copies), the text `10000 PTS`, the score
  value 10000, the sound commands volume, sweep, second and third exit, and the "nth time" jumps.
- Code that no normal game reached was run in the emulator by changing RAM at the right moment (`tools/mesen/forced.lua`): stage 256
  (the internal number continues as 252; the displayed one is a separate decimal counter, 999 is followed by 000), 256 challenging stages, 255 seconds in a stage, 255 ships in reserve, docking from the left, the ship being hit while it
  docks (the second one takes over), the left half of the dual ship being hit. The unused sound commands work, too.
- Four instructions can never run (`docs/coverage.txt`): the carries at `$CA5A`, `$CD18` and `$D560`, because the addresses they would
  correct are fixed and never cross a page, and `$DEA1`, because direction 0 is handled before. The log also misses the first instruction, `$C000`.

## Legal

Galaga is a trademark and copyrighted work of its owner (Bandai Namco Entertainment). This is an unofficial project for study and
preservation, not affiliated with or endorsed by them. The [MIT license](LICENSE) covers the original work of this repository:
the tools, the names, comments and documentation. It gives no rights to the game itself: its code, texts, music, flight paths and
graphics. Do not distribute ROMs built from these sources.
