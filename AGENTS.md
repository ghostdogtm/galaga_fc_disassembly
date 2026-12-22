# Galaga (J) - disassembly

Byte-exact ca65/ld65 disassembly of **Galaga (J) [!].nes** (Namco, Famicom, mapper 0 NROM-128: 16 KB PRG at
`$C000-$FFFF`, 8 KB CHR ROM). Vectors: NMI `$C0C8`, RESET and IRQ `$C000`. Game knowledge and formats: `README.md`.

## Build and check

```
python tools/disasm.py --build    # labels -> src/, assemble, compare: must print IDENTICAL
python tools/lint_labels.py       # 0 problems
python tools/reloc_test.py        # 0 pointers that did not move
python tools/selftest.py          # OK
make test PYTHON=python           # all of them (on Windows plain python3 may be the Microsoft Store stub)
make check-u PYTHON=python        # IDENTICAL: the U version from the same sources (needs its dump)
```

No graphics in git: `python tools/extract_graphics.py` takes them from the user's dump (`src/chr/`, `gfx/` are ignored).

## Rules

- The hand-edited sources are `tools/labels/rom.txt`, `ram.txt` and `const.txt`. **`disasm.py` overwrites `src/`**;
  never edit `src/` by hand. Songs, flight paths and VRAM packets are printed by `tools/formats.py`.
- Texts, music and flight paths are edited in `edit/*.txt` (`tools/edit_tool.py import`, after `disasm.py`, which restores the
  original `src/`); commit the original ones unless the user wants a hack. Build `game32.nes`: the 16 KB ROM is full.
- What differs between the versions: `segment` and `asm` lines in `rom.txt`, `VERSIONS` and `CONFIG*` in `disasm.py`.
- Run all checks after every change.
- Zero page `$00-$3F` is shared by all routines: name its use in one routine with `alias` in `rom.txt`, not in `ram.txt`.
  A new alias must not cover code that uses the byte for something else.
- Every `#<name` / `#>name` pair of a ROM address needs `imm LO HI` in `rom.txt`, otherwise it does not move with the code and
  the relocation test cannot see it. RAM and VRAM addresses are `use` lines in `const.txt`.
- No magic numbers: name immediates and data in `const.txt` (`@var`, `use`, `data`). What stays numeric is listed at the top
  of that file.
- `unknown` in `docs/coverage.txt` must stay 0. `(?)` marks an assumption in the label files; there are none at the moment.
- Language of docs, comments and labels: English. Answer the user in their language.
- git: commit after all checks pass, with the generated `src/`. Never commit ROMs, extracted graphics, `.mhtml` pages or the
  emulator; push only when the user asks for it.
- Emulator: `mcp__mesen__*` tools, one instance at a time; docs in `docs/mesen-agents/` (not in git) or `read_doc`.
  Coverage: `load_rom`, `load_cdl`, `get_cpu_state`, `run_lua` with `tools/mesen/bot.lua` (keep=true), `run_frames`, `save_cdl`.
  `tools/mesen/forced.lua` forces rare cases (loaded together with the bot). Options are at the top of the bot. Scripts cannot open files: pass its text as `code`.
