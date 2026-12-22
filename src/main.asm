; Galaga (J) - ca65 disassembly. Build: assemble.bat (or make)

.include "defines.inc"
.include "ram.inc"
.include "const.inc"
.include "charmap.inc"
.include "version.inc"
.include "macros.inc"

.segment "HEADER"
  .incbin "../header.bin", 0, 4
  .byte PRG_BANKS                 ; 16 KB each
  .incbin "../header.bin", 5

; PRG ROM, CPU $C000-$FFFF (16KB, NROM-128; the CPU also sees it at $8000-$BFFF), split into src/prg/*.asm (module lines in tools/labels/rom.txt).
; Line comments: flags C = code (CDL), T = code found by static tracing, D = data read (CDL),
;   J = jump target, S = subroutine entry; then file offset, CPU address, bytes.
; Data that neither the CDL nor the tracer reached is marked "unknown".
.segment "PRG"
.include "prg/boot.asm"         ; $C000 reset, main loop, NMI, switching between the main loop and the game task
.include "prg/vram.asm"         ; $C117 packets for the PPU, screen on / off, palette
.include "prg/util.asm"         ; $C2D2 joypads, jump tables, random numbers, decimal counters, directions
.include "prg/sprites.asm"      ; $C500 objects, shots, explosions and stars -> OAM
.include "prg/score.asm"        ; $C8AB points, high score, extra ship, score display
.include "prg/hud.asm"          ; $CA91 stage badges, ships in reserve
.include "prg/beam.asm"         ; $CC38 tractor beam of the bosses
.include "prg/game.asm"         ; $CD1F title, demo and game loop, two players, stage change, challenging stage results
.segment SEG_TITLE
.include "prg/screens.asm"      ; $D29C title screen and game screen
.include "prg/formation.asm"    ; $D322 the 40 places of the formation: drawing, breathing, joining and leaving
.include "prg/waves.asm"        ; $D820 enemies that enter a stage, attacks from the formation
.include "prg/enemies.asm"      ; $DB8E behaviours and flight path interpreter
.include "prg/shots.asm"        ; $E079 shots of the ship, bullets of the enemies
.include "prg/fighter.asm"      ; $E22B states of the ship: single, dual, captured, rescued
.include "prg/collision.asm"    ; $E54E hits, points and explosions
.include "prg/difficulty.asm"   ; $E930 stage parameters and their tables
.include "prg/sound.asm"        ; $EB33 sound engine
.segment SEG_SONGS
.include "prg/music.asm"        ; $EE4D sound data
.segment SEG_SONGS
.include "prg/paths.asm"        ; $F2CB flight path data
.segment "PRG"
.include "prg/stars.asm"        ; $F7E9 star field
.segment SEG_TEXTS
.include "prg/texts.asm"        ; $F83B texts, palettes and attributes as VRAM packets
.segment "DATA"
.include "prg/tables.asm"       ; $FA0C sprite tiles, scores, HUD, formation geometry, title screen
.include "prg/wavedata.asm"     ; $FE3D order and intervals of the entering enemies, attack order
.include "prg/motion.asm"       ; $FEF9 path addresses, speed vectors, interrupt vectors

.include "chr.asm"
