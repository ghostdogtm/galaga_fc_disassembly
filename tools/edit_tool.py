#!/usr/bin/env python3
"""Texts, music and flight paths <-> text files that are easy to edit.

  python tools/edit_tool.py export [texts] [music] [paths] [--force]    ROM -> edit/*.txt
  python tools/edit_tool.py import [texts] [music] [paths] [--out DIR]  edit/*.txt -> src/prg/*.asm

Without names all three are done. export does not overwrite an edited file without --force. import checks the files, then
rewrites src/prg/music.asm and paths.asm and the text lines of texts.asm and tables.asm. tools/disasm.py writes the original
sources again: run import after it. The syntax is explained at the top of each file.

The unchanged files build the original ROM. It is full: when a change needs more room, build the 32 KB version (make game32.nes).
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import disasm as d  # noqa: E402
import formats  # noqa: E402

FILES = ('texts', 'music', 'paths')


class ToolError(Exception):
    pass


class Source:
    """names, constants and (only for the export) bytes"""
    def __init__(self, rom=False):
        labels = os.path.join(HERE, 'labels')
        user = d.load_rom_labels(os.path.join(labels, 'rom.txt'))
        self.labels = {i: n for i, (n, _c) in user['labels'].items() if n[0] != '@'}
        self.comments = {n: c for n, c in user['labels'].values() if n[0] != '@'}
        self.addr = {n: i for i, n in self.labels.items()}
        self.ranges = {k: (lo, hi) for k, lo, hi, _a in user['formats'] if k in ('song', 'path')}
        consts = d.load_consts(os.path.join(labels, 'const.txt'))
        self.vals = {}
        for name, expr, _c, _w in consts['defs']:
            try:                                                # constants that need RAM names are not used here
                self.vals[name] = d.eval_expr(expr, self.vals, '')
            except SystemExit:
                pass
        self.rom = d.load_rom(os.path.join(ROOT, d.ROM_NAME))[16:16 + d.SIZE] if rom else None

    def names(self, prefix, strip=True):
        """value -> name in lower case without the prefix; the first one wins"""
        out = {}
        for n, v in self.vals.items():
            if n.startswith(prefix):
                out.setdefault(v, n[len(prefix):].lower())
        return out

    def items(self, kind):
        """[(name, index, end)] of the songs or paths"""
        lo, hi = self.ranges[kind]
        s = sorted(i for i in self.labels if lo <= i <= hi)
        return [(self.labels[a], a, b) for a, b in zip(s, s[1:] + [hi + 1])]


def lines_of(path):
    """[(where, text without comment)]"""
    if not os.path.exists(path):
        raise ToolError('%s is missing: run export first' % path)
    out = []
    for n, l in enumerate(open(path, encoding='utf-8'), 1):
        l = re.sub(r'"[^"]*"', lambda m: m[0].replace(';', '\0'), l).split(';')[0].replace('\0', ';').strip()
        if l:
            out.append(('%s:%d' % (os.path.basename(path), n), l))
    return out


def number(where, s, lo=0, hi=255):
    try:
        v = int(s[1:], 16) if s[:1] == '$' else int(s)
    except ValueError:
        raise ToolError('%s: %r is not a number' % (where, s))
    if not lo <= v <= hi:
        raise ToolError('%s: %s must be %d-%d' % (where, s, lo, hi))
    return v


def module(src, kind, name, title, data, labels):
    """source text of a module that contains only data in one format"""
    f = formats.Formats(bytes(data), dict(labels), src.vals, None)
    f.run(kind, 0, len(data) - 1, None)
    out = ['; Galaga (J) - %s: %s' % (name, title), '; Written by tools/edit_tool.py from edit/%s.txt' % name, '']
    i = 0
    while i < len(data):
        for n in (labels.get(i), f.local.get(i)):
            if n:
                c = src.comments.get(n)
                out.append('%-33s ; %s' % (n + ':', c) if c else n + ':')
        text, n = f.lines[i]
        out.append('  ' + text)
        i += n
    return '\n'.join(out) + '\n'


# ------------------------------------------------------------------------------------------------ music
MUSIC_HEAD = """; Galaga: music and sound effects. Edit, then: python tools/edit_tool.py import music, assemble.bat (or: make edit)
;
; song NAME CHANNEL control sweep high [low]     channel: square1 square2 triangle noise; first values of its registers
;   N: notes          the following notes last N frames (1-135; 60 frames = 1 second)
;   A2 C#3 G#5        notes, octaves change at C; A1 (55 Hz) - G#9. The triangle sounds an octave lower
;   -                 no new note, only the time passes
;   $00-$5F           noise: period as a note number
;   duty V, envelope V, volume V, control V      bits of the control register (volume, timbre, envelope)
;   sweep V, length V                            sweep register; length counter bits
;   loop1 N LABEL     jump to LABEL until the line was reached N times (also loop2, loop3 for nested loops)
;   exit1 N LABEL     jump to LABEL when the line is reached the Nth time (exit2, exit3, nth1-nth3: more counters)
;   reset             clears the counters, needed when an interrupted song left them behind
;   jump LABEL        LABEL: marks a place; SONG.LABEL is a place in a song further down
;   end
; Counters are shared by all sounds that play. A song and all its jumps must stay inside 255 bytes from its start.
; All songs must be there, in any order; the program starts them by name.
"""
CHANNELS = {1: 'square1', 2: 'square2', 3: 'triangle', 4: 'noise'}
PITCH = ('A', 'A#', 'B', 'C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#')


def note_name(b):
    return PITCH[b >> 3] + str((b & 7) + (1 if b >> 3 < 3 else 2))


def commands(src):
    return {v: n for v, n in src.names('SCMD_').items() if v >= 0xE8}


def argc(name):
    return 0 if name in ('end', 'loop_reset') else 2 if re.search(r'\d$', name) else 1


def export_music(src):
    rom, cmds = src.rom, commands(src)
    songs = src.items('song')
    parsed, targets = {}, {}
    for name, a, b in songs:
        i, items = a + (5 if rom[a] == 4 else 4), []
        while i < b:
            c = cmds.get(rom[i]) if rom[i] >= 0xE8 else None
            k = argc(c) if c else 0
            if c and rom[i] >= 0xF0:
                t = a + rom[i + k]
                targets[t] = next(n for n, x, y in songs if x <= t < y)
            items.append((i, rom[i], c, rom[i + 1:i + 1 + k]))
            i += 1 + k
        parsed[name] = items
    start = {n: a for n, a, _b in songs}

    def label(t, here):
        s = targets[t]
        return ('' if s == here else s[4:] + '.') + 'part%02X' % (t - start[s])
    out = [MUSIC_HEAD]
    for name, a, b in songs:
        n = 5 if rom[a] == 4 else 4
        out += ['', 'song %s %s %s%s' % (name[4:], CHANNELS[rom[a]], ' '.join('$%02X' % x for x in rom[a + 1:a + n]),
                                        '   ; ' + src.comments[name] if src.comments[name] else '')]
        line = ''

        def flush():
            nonlocal line
            if line:
                out.append('  ' + line.strip())
            line = ''
        for i, v, c, args in parsed[name]:
            if i in targets:
                flush()
                out.append('%s:' % label(i, name))
            if c:
                flush()
                args = ['$%02X' % x for x in args]
                if v >= 0xF0:
                    args[-1] = label(a + rom[i + len(args)], name)
                    if len(args) == 2:
                        args[0] = str(rom[i + 1])
                out.append('  ' + ' '.join([{'loop_reset': 'reset'}.get(c, c)] + args))
            elif v > 0x60:
                if len(line) > 60:
                    flush()
                line += '  %d:' % (v - 0x60)
            else:
                if len(line) > 90:
                    flush()
                line += ' ' + ('-' if v == 0x60 else '$%02X' % v if rom[a] == 4 else note_name(v))
        flush()
    return '\n'.join(out) + '\n'


def import_music(src, path):
    byname = {('reset' if n == 'loop_reset' else n): v for v, n in commands(src).items()}
    notes = {note_name(b): b for b in range(0x60)}
    data, labels, marks, jumps, order, cur = bytearray(), {}, {}, [], [], None
    chan = {n: v for v, n in CHANNELS.items()}
    known = [n for n, _a, _b in src.items('song')]
    ended = True
    for where, l in lines_of(path):
        w = l.split()
        if w[0] == 'song':
            if len(w) < 3 or 'Song' + w[1] not in known or w[1] in order:
                raise ToolError('%s: unknown or repeated song' % where)
            if not ended:
                raise ToolError('%s: the song before does not finish with end or jump' % where)
            if w[2] not in chan or len(w) != (7 if w[2] == 'noise' else 6):
                raise ToolError('%s: song NAME CHANNEL and %d values' % (where, 4 if w[2] == 'noise' else 3))
            cur = w[1]
            order.append(cur)
            labels[len(data)] = 'Song' + cur
            marks[cur] = {'': len(data)}
            data += bytes([chan[w[2]]] + [number(where, x) for x in w[3:]])
            ended = False
            continue
        if cur is None:
            raise ToolError('%s: no song yet' % where)
        m = re.match(r'([A-Za-z_]\w*):$', l)
        if m and m[1] not in notes:
            if m[1] in marks[cur]:
                raise ToolError('%s: label %s twice' % (where, m[1]))
            marks[cur][m[1]] = len(data)
            continue
        if w[0] in byname:
            c, k = w[0], argc('loop_reset' if w[0] == 'reset' else w[0])
            if len(w) != 1 + k:
                raise ToolError('%s: %s needs %d value(s)' % (where, c, k))
            data.append(byname[c])
            if byname[c] >= 0xF0:
                if k == 2:
                    data.append(number(where, w[1], 1))
                jumps.append((where, len(data), cur, w[-1]))
                data.append(0)
            elif k:
                data.append(number(where, w[1]))
            ended = c in ('end', 'jump')
            continue
        for x in w:
            ended = False
            if re.match(r'\d+:$', x):
                data.append(0x60 + number(where, x[:-1], 1, 0xE7 - 0x60))
            elif x == '-':
                data.append(0x60)
            elif x in notes:
                data.append(notes[x])
            else:
                data.append(number(where, x, 0, 0x5F))
    if not ended:
        raise ToolError('the last song does not finish with end or jump')
    missing = [n for n in known if n[4:] not in order]
    if missing:
        raise ToolError('missing: ' + ' '.join(missing))
    for where, at, song, target in jumps:
        s, _, t = target.rpartition('.')
        if (s or song) not in marks or t not in marks[s or song]:
            raise ToolError('%s: unknown label %s' % (where, target))
        o = marks[s or song][t] - marks[song]['']
        if not 0 <= o <= 255:
            raise ToolError('%s: %s is not inside 255 bytes from the start of the song' % (where, target))
        data[at] = o
    starts = sorted(labels) + [len(data)]
    for a, b in zip(starts, starts[1:]):
        if b - a > 256:
            raise ToolError('%s has %d bytes, 256 are possible' % (labels[a], b - a))
    return {'music.asm': module(src, 'song', 'music', 'sound data', data, labels)}, len(data)


# ------------------------------------------------------------------------------------------------ flight paths
PATHS_HEAD = """; Galaga: flight paths. Edit, then: python tools/edit_tool.py import paths, assemble.bat (or: make edit)
;
; path NAME
;   go N, right N, left N      flies on, or first turns by 15 degrees; N = 0-63 is the time. One frame uses 1-4 units:
;                              speed 1.5: 1, 2: 1.5, 2.5: 2, 3.25: 2.5, 4: 3.25, 0: 1 (the way is about the same at any speed)
;   12x right 2                the same step 12 times (1-32)
;   x N, y N                   position; dir up|right_up|right|right_down|down|left or 0-23 (clockwise, 0 = up)
;   speed 0|1.5|2|2.5|3.25|4   pixels per frame; faster, slower = one step
;   max_speed                  speed 4, only in stages with allowMaxSpeed; stage_speed = the attack speed of the stage
;   do BEHAVIOUR               fly_to_slot, fly_out, start_beam, turn_to_ship ... (BEH_* in tools/labels/const.txt)
;   wait_y N                   flies straight on until y is N or more
;   join                       returns to the formation, except in the final attack
;   appear                     to the top of the screen, above its place or at random
;   goto PATH                  goes on with another path
;   twin1, twin2               lets the first / second twin of a transformed enemy start
; Several steps can be on one line, separated by commas. left and right change places when a path is flown mirrored; x is then
; 192 - x. A path without goto or do ... at its end runs on into the next one, so the order matters.
; At most 256 bytes until the end of a path.
"""
TURNS = ('go', 'right', 'left')
SPEEDS = {'0': 0x00, '1.5': 0x20, '2': 0x40, '2.5': 0x60, '3.25': 0x80, '4': 0xA0}
FINAL = ('fly_to_slot', 'remove', 'fly_out', 'turn_to_ship', 'fly_out_kept', 'captive_gone', 'fly_out_twin')


def path_tables(src):
    cmd = src.names('PCMD_')
    beh = src.names('BEH_')
    dirs = {v: n for v, n in src.names('DIR_').items() if n in ('up', 'right_up', 'right', 'right_down', 'down', 'left')}
    lab = {}
    lo, hi = src.ranges['path']
    for v, n in src.names('PATH_').items():                     # number -> name of the path
        if v < 0x30 and src.vals.get('PATH_' + n.upper()) == v:
            lab[v] = n
    return cmd, beh, dirs, lab


def export_paths(src):
    rom = src.rom
    cmd, beh, dirs, pathno = path_tables(src)
    speeds = {v: n for n, v in SPEEDS.items()}
    out = [PATHS_HEAD]
    for name, a, b in src.items('path'):
        out += ['', 'path %s%s' % (name[4:], '   ; ' + src.comments[name] if src.comments[name] else '')]
        i, line, rep = a, [], ''

        def flush():
            nonlocal line
            if line:
                out.append('  ' + ', '.join(line))
            line = []
        while i < b:
            v = rom[i]
            i += 1
            if v < 0xC0:
                line.append('%s%s %d' % (rep, TURNS[v >> 6], v & 63))
                rep = ''
            elif v < 0xE0:
                rep = '%dx ' % ((v & 31) + 1)
                continue
            else:
                c = cmd[v]
                if c == 'behaviour':
                    x = beh[rom[i]]
                    i += 1
                    if x == 'wait_y':
                        line.append('wait_y %d' % rom[i])
                        i += 1
                    else:
                        line.append('do ' + x)
                elif c in ('x', 'y', 'dir', 'speed', 'goto'):
                    x = rom[i]
                    i += 1
                    line.append(c + ' ' + {'dir': lambda: dirs.get(x, str(x)), 'speed': lambda: speeds[x],
                                           'goto': lambda: pathno[x]}.get(c, lambda: str(x))())
                else:
                    line.append(c)
            if len(', '.join(line)) > 80 or line[-1].split()[0] in ('do', 'wait_y', 'goto', 'appear', 'join'):
                flush()
        flush()
    return '\n'.join(out) + '\n'


def import_paths(src, path):
    cmd, beh, dirs, pathno = path_tables(src)
    cmd, beh, dirs, pathno = ({n: v for v, n in t.items()} for t in (cmd, beh, dirs, pathno))
    known = [n for n, _a, _b in src.items('path')]
    data, labels, ends = bytearray(), {}, []
    for where, l in lines_of(path):
        if l.startswith('path '):
            n = 'Path' + l.split()[1]
            if n not in known or n in labels.values():
                raise ToolError('%s: unknown or repeated path' % where)
            if len(data) in labels:
                raise ToolError('%s: the path before is empty' % where)
            labels[len(data)] = n
            continue
        if not labels:
            raise ToolError('%s: no path yet' % where)
        for step in l.split(','):
            w = step.split()
            if not w:
                continue
            m = re.match(r'(\d+)x$', w[0])
            if m:
                data.append(0xC0 + number(where, m[1], 1, 32) - 1)
                w = w[1:]
                if not w or w[0] not in TURNS:
                    raise ToolError('%s: only go, right and left can be repeated' % where)
            c = w[0]
            args = 1 if c in TURNS + ('x', 'y', 'dir', 'speed', 'goto', 'do', 'wait_y') else 0
            if len(w) != 1 + args or not (c in cmd or c in TURNS + ('do', 'wait_y')) or c == 'behaviour':
                raise ToolError('%s: cannot understand %r' % (where, step.strip()))
            if c in TURNS:
                data.append(TURNS.index(c) << 6 | number(where, w[1], 0, 63))
            elif c == 'wait_y':
                data += bytes([cmd['behaviour'], beh['wait_y'], number(where, w[1])])
            elif c == 'do':
                if w[1] not in beh or w[1] == 'wait_y':
                    raise ToolError('%s: unknown behaviour %s' % (where, w[1]))
                data += bytes([cmd['behaviour'], beh[w[1]]])
                if w[1] in FINAL:
                    ends.append(len(data))
            else:
                data.append(cmd[c])
                if c in ('x', 'y'):
                    data.append(number(where, w[1]))
                elif c == 'dir':
                    data.append(dirs[w[1]] if w[1] in dirs else number(where, w[1], 0, 23))
                elif c in ('speed', 'goto'):
                    t = SPEEDS if c == 'speed' else pathno
                    if w[1] not in t:
                        raise ToolError('%s: unknown %s %s' % (where, c, w[1]))
                    data.append(t[w[1]])
                    if c == 'goto':
                        ends.append(len(data))
    missing = [n for n in known if n not in labels.values()]
    if missing:
        raise ToolError('missing: ' + ' '.join(missing))
    for a, n in labels.items():
        e = min([x for x in ends if x > a], default=None)
        if e is None:
            raise ToolError('%s has no end (goto, do fly_to_slot, do fly_out ...)' % n)
        if e - a > 256:
            raise ToolError('%s has %d bytes until its end, 256 are possible' % (n, e - a))
    return {'paths.asm': module(src, 'path', 'paths', 'flight path data', data, labels)}, len(data)


# ------------------------------------------------------------------------------------------------ texts
GAME, PANEL, TITLE = (0x2000, 0, 23), (0x2000, 24, 31), (0x2800, 0, 31)     # name table, first and last column
# name: (label, number of the packet, area, max length, can it be moved?, comment)
TEXTS = {
    'Pause': ('TxtPause', 0, PANEL, 8, 1, 'blinks'),
    'Player': ('TxtPlayer', 0, GAME, 7, 0, 'the number of the player follows'),
    'GameOver': ('TxtGameOver', 0, GAME, 24, 1, ''),
    'Stage': ('TxtStage', 0, GAME, 6, 0, 'the number of the stage follows'),
    'Ready': ('TxtReady', 0, GAME, 24, 1, ''),
    'Start': ('TxtStart', 0, GAME, 24, 1, ''),
    'Challenge': ('TxtChallenge', 0, GAME, 24, 1, ''),
    'Perfect': ('TxtPerfect', 0, GAME, 24, 1, 'blinks'),
    'NumberOfHits': ('TxtNumberOfHits', 0, GAME, 15, 0, 'after a challenging stage; the number follows'),
    'Bonus': ('TxtBonus', 0, GAME, 24, 1, 'must lie inside the place of SpecialBonus, which clears it'),
    'SpecialBonus': ('TxtSpecialBonus', 0, GAME, 24, 1, ''),
    'Hundreds': ('TxtHundreds', 0, GAME, 6, 0, 'behind the number of the bonus: its two zeros and the unit'),
    'Result': ('ResultTexts', 0, GAME, 24, 1, 'results after the game'),
    'ShotsFired': ('ResultTexts', 1, GAME, 14, 1, 'must end before column 15: the number'),
    'ResultHits': ('ResultTexts', 2, GAME, 14, 1, 'must end before column 15: the number'),
    'Ratio': ('ResultTexts', 3, GAME, 17, 1, 'must end before column 18: the number'),
    'Captured': ('TxtCaptured', 0, GAME, 24, 1, ''),
    'TitleHighScore': ('TitleScores', 0, TITLE, 10, 1, 'title'),
    'Title1Up': ('TitleScores', 1, TITLE, 7, 1, 'title'),
    'Title2Up': ('TitleScores', 2, TITLE, 7, 1, 'title'),
    'High': ('TxtHighScore', 0, PANEL, 8, 1, 'side panel, two lines'),
    'Score': ('TxtHighScore', 1, PANEL, 7, 1, ''),
    'Panel1Up': ('Txt1up', 0, PANEL, 8, 1, 'side panel, blinks'),
    'Panel2Up': ('Txt2up', 0, PANEL, 8, 1, 'side panel, blinks'),
    'StageNumber': ('TxtStageNumber', 0, PANEL, 6, 1, 'side panel from stage 200 on, instead of the badges'),
    'OnePlayer': ('TitlePackets', 6, TITLE, 20, 1, 'title menu'),
    'TwoPlayers': ('TitlePackets', 7, TITLE, 20, 1, 'title menu'),
    'Copyright': ('TitlePackets', 9, TITLE, 32, 1, 'title'),
    'AllRights': ('TitlePackets', 10, TITLE, 32, 1, 'title'),
}
LIMITS = {'ShotsFired': 15, 'ResultHits': 15, 'Ratio': 18}
HERO = 'Hero'                                                   # 5 tiles without address and length
CHARS = {**{c: t for t, c in formats.CHARS.items()}, '©': 0x29}
TEXTS_HEAD = """; Galaga: texts. Edit, then: python tools/edit_tool.py import texts, assemble.bat (or: make edit)
;
; NAME = "TEXT" at column,row      the place of the first character (rows 0-29). The game screen has columns 0-23, the side
;                                  panel 24-31, the title screen 0-31. "at center,row" computes the column.
; Texts without "at" have a fixed place. "max" is the room for the text. A text cannot be empty, but it can be " ".
; Characters: 0-9 A B C D E F G H I L M N O P R S T U V Y space - . ! = % ©   {$41} = any background tile by number (right half of gfx/sheet_00.png).
; The font has no J K Q W X Z: their tiles are parts of the title logo.
; New letters: draw a tile in gfx/sheet_00.png, run python tools/chr_tool.py png2chr, then name the tile before the texts:
;   char Ж = $80
; Colours belong to areas of the screen and do not move with a text.
; They change the J version (16 or 32 KB); the title screen of the U version has its own texts in tools/labels/rom.txt.
; Not here: the logos GALAGA and NAMCOT (pictures), and the text 10000 PTS, which the game never shows.
"""


def packet_at(rom, i, k):
    for _ in range(k):
        i += 3 + rom[i + 2]
    return rom[i] | rom[i + 1] << 8, rom[i + 3:i + 3 + rom[i + 2]]


def export_texts(src):
    back = {t: c for c, t in CHARS.items()}

    def show(data):
        return '"%s"' % ''.join(back.get(b, '{$%02X}' % b) for b in data)
    out = [TEXTS_HEAD]
    for name, (label, k, _area, room, move, c) in TEXTS.items():
        a, data = packet_at(src.rom, src.addr[label], k)
        t = '%-15s = %s' % (name, show(data)) + (' at %d,%d' % (a & 31, (a & 0x3FF) >> 5) if move else '')
        out.append('%-56s ; max %d%s' % (t, room, ': ' + c if c else ''))
    i = src.addr['TxtHero']
    out.append('%-56s ; max 5: before the millions, from 7000000 points on' % ('%-15s = %s' % (HERO, show(src.rom[i:i + 5]))))
    return '\n'.join(out) + '\n'


def import_texts(src, path, srcdir):
    chars, found = dict(CHARS), {}
    for where, l in lines_of(path):
        m = re.match(r'char (\S) = (\$?\w+)$', l)
        if m:
            chars[m[1]] = number(where, m[2])
            continue
        m = re.match(r'(\w+)\s*=\s*"(.*)"(?:\s+at\s+(\w+)\s*,\s*(\d+))?$', l)
        if not m or m[1] not in TEXTS and m[1] != HERO or m[1] in found:
            raise ToolError('%s: unknown or repeated text, or a mistake in the line' % where)
        name, text = m[1], m[2]
        data = []
        for x in re.findall(r'\{[^}]*\}|.', text):
            if len(x) > 1:
                data.append(number(where, x[1:-1]))
            elif x in chars:
                data.append(chars[x])
            else:
                raise ToolError('%s: no tile for %r%s' % (where, x, ': the font lacks this letter, draw it and name it with char'
                                                          if x in formats.NO_LETTER else ''))
        room = 5 if name == HERO else TEXTS[name][3]
        if not 1 <= len(data) <= room:
            raise ToolError('%s: %s has %d characters, 1-%d are possible' % (where, name, len(data), room))
        if name == HERO:
            found[name] = (None, data + [chars[' ']] * (5 - len(data)))
            continue
        _l, _k, (nt, c0, c1), _r, move, _c = TEXTS[name]
        addr = None
        if move:
            if not m[3]:
                raise ToolError('%s: at column,row is missing' % where)
            row = number(where, m[4], 0, 29)
            end = LIMITS.get(name, c1 + 1)
            col = (c0 + c1 + 1 - len(data)) // 2 if m[3] == 'center' else number(where, m[3], c0, c1)
            if col + len(data) > end:
                raise ToolError('%s: %s must end before column %d' % (where, name, end))
            addr = nt + row * 32 + col
        elif m[3]:
            raise ToolError('%s: the place of %s is fixed' % (where, name))
        found[name] = (addr, data)
    missing = [n for n in list(TEXTS) + [HERO] if n not in found]
    if missing:
        raise ToolError('missing: ' + ' '.join(missing))
    (a, x), (b, y) = found['Bonus'], found['SpecialBonus']
    if not (b <= a and a + len(x) <= b + len(y)):
        raise ToolError('Bonus must lie inside the place of SpecialBonus')
    files, size = {}, 0
    for f in ('texts.asm', 'tables.asm'):
        files[f] = open(os.path.join(srcdir, 'prg', f), encoding='utf-8').read().split('\n')
    for name, (addr, data) in found.items():
        label, k = ('TxtHero', 0) if name == HERO else TEXTS[name][:2]
        lines = next((ls for ls in files.values() if any(x.startswith(label + ':') for x in ls)), None)
        if lines is None:
            raise ToolError('%s is not in the sources' % label)
        i = next(j for j, x in enumerate(lines) if x.startswith(label + ':')) + 1
        if name == HERO:
            while lines[i].startswith('  .byte'):
                del lines[i]
            lines.insert(i, '  .byte ' + formats.tiles(data))
            continue
        def next_word(i):                                       # skips the lines of the U version
            u = False
            while u or not lines[i].startswith('  .word'):
                u = (u or lines[i].startswith('.ifdef VERSION_U')) and not lines[i].startswith('.else')
                i += 1
            return i
        i = next_word(i)
        for _ in range(k):
            i = next_word(i + 1)
        e = i + 1
        if lines[e].startswith('.ifdef'):                       # its length differs between the versions
            e = next(j for j in range(e, len(lines)) if lines[j].startswith('.endif')) + 1
        while lines[e].startswith('  .byte'):
            e += 1
        word = lines[i] if addr is None else '  .word ' + formats.vram(addr)
        lines[i:e] = [word, '  .byte %d, %s' % (len(data), formats.tiles(data))]
        size += len(data)
    return {f: '\n'.join(ls) for f, ls in files.items()}, size


# ------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=('export', 'import'))
    ap.add_argument('what', nargs='*', help='texts, music, paths')
    ap.add_argument('--dir', default=os.path.join(ROOT, 'edit'), help='folder of the text files')
    ap.add_argument('--out', default=os.path.join(ROOT, 'src'), help='folder of the sources')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    if set(a.what) - set(FILES):
        ap.error('choose from: ' + ', '.join(FILES))
    try:
        src = Source(rom=a.action == 'export')
        results = []
        for what in a.what or FILES:
            path = os.path.join(a.dir, what + '.txt')
            if a.action == 'export':
                text = globals()['export_' + what](src)
                if os.path.exists(path) and open(path, encoding='utf-8').read() != text and not a.force:
                    raise ToolError('%s was edited; --force writes the original again' % path)
                os.makedirs(a.dir, exist_ok=True)
                results.append((path, text))
            else:
                args = (src, path, a.out) if what == 'texts' else (src, path)
                new, size = globals()['import_' + what](*args)
                results += [(os.path.join(a.out, 'prg', f), t) for f, t in new.items()]
                print('%s: %d bytes' % (what, size))
        for path, text in results:                              # only when everything is correct
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
            print('wrote ' + os.path.relpath(path, ROOT) if os.path.splitdrive(path)[0] == os.path.splitdrive(ROOT)[0] else path)
    except ToolError as e:
        sys.exit('error: %s' % e)


if __name__ == '__main__':
    main()
