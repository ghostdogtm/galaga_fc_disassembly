#!/usr/bin/env python3
"""Extract the graphics from your own dump of the game. They are not part of the repository, the build needs them.

  python tools/extract_graphics.py [ROM] [--force]

ROM: path of the dump; without it every *.nes file of the project folder is tried. The dump is recognised by its SHA-1
(the 16 bytes of the iNES header do not matter).
Writes src/chr/chr_0.chr, src/chr/chr_1.chr (pattern tables for the assembler) and gfx/sheet_00.png (for editing,
python tools/chr_tool.py png2chr converts it back). Files that differ from the original, that is edited graphics, are
kept unless --force is given.
"""
import argparse
import glob
import hashlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import chr_tool  # noqa: E402

SIZE = 0x4000 + 0x2000                                   # PRG + CHR
SHA1 = '13854ef3982a19317b8ab96a6ca48db71192a20a'       # of PRG + CHR, without the header
FILES = ('src/chr/chr_0.chr', 'src/chr/chr_1.chr', 'gfx/sheet_00.png')


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def is_original(path):
    d = read(path)
    return d[:4] == b'NES\x1a' and hashlib.sha1(d[16:16 + SIZE]).hexdigest() == SHA1


def find_rom():
    for p in sorted(glob.glob(os.path.join(glob.escape(ROOT), '*.nes'))):
        if is_original(p):
            return p
    sys.exit('No dump of Galaga (J) [!] found in %s.\n'
             'Copy your own dump there, or give its path: python tools/extract_graphics.py ROM' % ROOT)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('rom', nargs='?')
    ap.add_argument('--out', default=ROOT)
    ap.add_argument('--force', action='store_true', help='replace edited graphics')
    a = ap.parse_args()
    if a.rom and not os.path.isfile(a.rom):
        sys.exit('%s: no such file' % a.rom)
    rom = a.rom or find_rom()
    if not is_original(rom):
        sys.exit('%s: not the expected dump, Galaga (J) [!] (SHA-1 of PRG + CHR: %s)' % (rom, SHA1))
    kept = []
    with tempfile.TemporaryDirectory() as tmp:
        chr_tool.split(rom, tmp)
        for name in FILES:
            new, path = read(os.path.join(tmp, name)), os.path.join(a.out, name)
            if os.path.exists(path) and not a.force and read(path) != new:
                kept.append(name)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(new)
            print('wrote ' + name)
    if kept:
        print('kept, because they were edited (--force replaces them): ' + ', '.join(kept))


if __name__ == '__main__':
    main()
