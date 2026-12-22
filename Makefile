# Build and verify the disassembly (needs ca65/ld65 and Python 3 in PATH; works on Linux, macOS and Windows)
# Python is called 'python3' on most Linux systems: make PYTHON=python3 (the default tries python3, then python)
PYTHON ?= $(shell command -v python3 2>/dev/null || command -v python)
ROM = Galaga (J) [!].nes
ROM_U = Galaga - Demons of Death (U) [!].nes
SRC = $(wildcard src/*.asm src/prg/*.asm src/*.inc) $(CHR)
CHR = src/chr/chr_0.chr src/chr/chr_1.chr

.PHONY: all graphics gen edit check check-u test clean

all: game.nes

game.nes: $(SRC) config.cfg
	ca65 -g src/main.asm -o src/game.o
	ld65 -C config.cfg -Ln game_labels.txt -m game.map -o game.nes src/game.o

# the same game with 32 KB PRG and free space
game32.nes: $(SRC) config32.cfg
	ca65 -g -D PRG32=1 src/main.asm -o src/game32.o
	ld65 -C config32.cfg -Ln game32_labels.txt -m game32.map -o game32.nes src/game32.o

# Galaga - Demons of Death (U)
game_u.nes: $(SRC) config_u.cfg
	ca65 -g -D VERSION_U=1 src/main.asm -o src/game_u.o
	ld65 -C config_u.cfg -Ln game_u_labels.txt -m game_u.map -o game_u.nes src/game_u.o

# the graphics are not in the repository: they come from your own dump of the game
$(CHR):
	$(PYTHON) tools/extract_graphics.py

graphics:
	$(PYTHON) tools/extract_graphics.py

# regenerate src/ from the ROM, CDL and tools/labels/*.txt (overwrites src/!)
gen:
	$(PYTHON) tools/disasm.py --build

# edit/*.txt -> src/, then assemble the 32 KB version (the 16 KB ROM is full: only game32.nes has room for longer data)
edit:
	$(PYTHON) tools/edit_tool.py import
	$(MAKE) game32.nes

# byte-for-byte comparison with the original ROM
check: game.nes
	$(PYTHON) tools/compare.py --original "$(ROM)"

# the same for the U version; needs its dump
check-u: game_u.nes
	$(PYTHON) tools/compare.py --built game_u.nes --original "$(ROM_U)"

test: check game32.nes
	$(PYTHON) tools/lint_labels.py
	$(PYTHON) tools/reloc_test.py
	$(PYTHON) tools/selftest.py

clean:
	rm -f game.nes game32.nes game_u.nes *.map *_labels.txt src/*.o
