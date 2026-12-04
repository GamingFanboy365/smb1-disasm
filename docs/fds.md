# Famicom Disk System and its BIOS

The Famicom Disk System (FDS) is a disk drive plus a *RAM adapter* that plugs
into the Famicom's cartridge slot. The Japanese disk release of *Super Mario
Bros.* runs on it. This page covers what the RAM adapter and its BIOS
provide, how the disk is laid out, and what this game actually uses.

The BIOS is Nintendo's code and isn't part of this project. Facts here that
come from the game's disk image are checked against it. The BIOS's own
behaviour is described as it applies to this game, and isn't checked
against the BIOS code.

## Memory map with the RAM adapter

| CPU range | Contents |
|---|---|
| `$0000-$07FF` | console RAM, as on any NES |
| `$4020-$4026` | RAM adapter registers (write) |
| `$4030-$4033` | RAM adapter registers (read) |
| `$4040-$4092` | extra sound channel |
| `$6000-$DFFF` | 32K RAM: game program and data loaded from disk |
| `$E000-$FFFF` | 8K BIOS ROM |

The PPU side has 8K of CHR RAM instead of CHR ROM. Graphics are loaded into
it from disk.

Because the CPU vectors at `$FFFA-$FFFF` belong to the BIOS, a game supplies
its own vectors at the top of its RAM, and the BIOS passes control on to
them:

| Address | Vector |
|---|---|
| `$DFF6`, `$DFF8`, `$DFFA` | three NMI vectors; a BIOS setting chooses which one is used |
| `$DFFC` | reset: where the game starts after loading |
| `$DFFE` | IRQ |

## Disk layout

A disk side is a sequence of blocks, each starting with a block-type byte.
On the *Super Mario Bros.* disk:

1. **Disk information** (type 1, 56 bytes). It starts with the text
   `*NINTENDO-HVC*`, followed by a maker code, the game code `SMA`, the side
   and disk numbers, and the **boot file code**: `$0F` here.
2. **File count** (type 2): 4.
3. One **file header** (type 3) and **file data** (type 4) per file. The
   header gives the file number, file ID, an 8-byte name, load address,
   size and kind (0 program RAM, 1 CHR RAM, 2 nametable).

| # | ID | Kind | Loads to | Size | Contents |
|---|---|---|---|---|---|
| 0 | `$00` | nametable | `$2800` | `$E0` | the license screen shown at boot |
| 1 | `$02` | CHR | `$0000` | `$2000` | graphics, byte-identical to the cartridge's CHR ROM |
| 2 | `$03` | program | `$6000` | `$4000` | first half of the program |
| 3 | `$04` | program | `$A000` | `$4000` | second half of the program |

## Booting

On power-up the BIOS reads the disk information block and loads every file
whose ID is at or below the boot file code. With code `$0F`, that is all four
files here. The license screen file (ID `$00`) goes straight into a
nametable. The BIOS compares it with its own copy before it lets the game
run. Once loading is done, the BIOS enters the game through the reset vector
at `$DFFC`.

## What Super Mario Bros. uses

Almost nothing from the BIOS. The whole program was traced from its
vectors:

- **NMI:** vector `$DFFA` = `$6087`. **Reset:** vector `$DFFC` = `$6000`.
  The other vector slots contain data, as the matching bytes in the
  cartridge do.
- **No calls into the BIOS:** no `JSR`/`JMP` targets in `$E000-$FFFF`.
- **One RAM adapter register:** the start-up code writes `$27` to the control
  register `$4025`, then executes `CLI`.
- **No writes into `$6000-$DFFF`:** the program treats its own RAM as if it
  were ROM.
- **The same game:** 10,704 instructions, the cartridge's 10,699 less its
  first `SEI` plus the six added below, arranged almost the same way about
  `$2000` lower in memory.

## Differences from the cartridge

`tools/port_annotations.py` lines the disk program up against the
cartridge's: all but four places match instruction for instruction
(`annotations/fds/00-alignment.txt`). They are described in
`annotations/fds/90-fds.txt`:

| Disk | Cartridge | Change |
|---|---|---|
| `$6000` | `$8000` | reset starts with `CLD`; the cartridge's leading `SEI` isn't there |
| `$604E` | `$804F` | `LDA #$27`, `STA $4025`, `CLI` added before NMI is turned on |
| `$6087` | (none) | a `CLI` in front of the NMI code; the NMI vector points at it |
| `$70E2` | `$90DC` | the RAM clear skips `$0100-$0103` as well |

The cartridge also has 12 unused `$FF` bytes after `RTS` instructions
(`$9BF6-$9BF7`, `$D6D6-$D6D8`, `$E432`, `$F2CA-$F2CF`). The disk has only two
of them, just before the sound engine, which makes room for the added code:
from the sound engine (`$D2D0` on disk, `$F2D0` on the cartridge) to the
vectors, everything is exactly `$2000` lower.

## Building it

`make ROM=game.fds` takes the disk side, with or without its 16-byte `FDS`
header. The generator reads the files out of it, lays the program and
graphics out like a cartridge image and links the program at `$6000`. The
rebuilt program and graphics are compared with the disk's.

## Converting to NROM

```bash
python3 tools/byor.py game.fds -o smb1-fds.nes
```

The program can't simply be copied to `$8000`, because every absolute
address and pointer into it, including the pointer tables split into low and
high bytes, must move up by `$2000`. `byor.py` generates the source from the
disk with `annotations/fds/`, which declares every pointer, and assembles it
twice: at `$6000`, where it must give back the disk program (a check on the
annotations), and at `$8000` for the cartridge. Two bytes then change:

- Both `CLI`s become `SEI`. A cartridge has no IRQ handler: the IRQ vector
  holds `$FFF0`, as on the retail cartridge, and the APU frame interrupt is
  only switched off by the sound engine, once per frame.
- The `STA $4025` stays. Nothing answers at that address on NROM.

The result is the disk version of the game laid out as on the disk, with the
disk's graphics as CHR ROM. `make` accepts it too and uses `annotations/fds/`
moved up by `$2000`.
