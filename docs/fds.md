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
- **The same game:** 10,699 instructions, as in the cartridge, arranged
  almost the same way about `$2000` lower in memory. The reset code starts
  with `CLD`; the cartridge's leading `SEI` isn't there.

Since the game leaves its RAM untouched and needs nothing from the BIOS once
it's running, it can live in ROM. That is why it can be converted to a plain
NROM cartridge.

## Converting to NROM (to do)

The program can't simply be copied to `$8000`. Its layout differs a little
from the cartridge's, so every absolute address and pointer into
`$6000-$DFFF` must move up by `$2000`. That includes the pointer tables
split into low and high bytes. The plan is to disassemble the disk program
with the same tooling, label its pointer tables, and reassemble it at
`$8000`. Two start-up details also need care on a cartridge:

- The `STA $4025` does nothing without the RAM adapter. It can stay.
- After `CLI`, the APU frame-counter interrupt could fire before the sound
  engine first writes `$4017`. The conversion has to disable that interrupt
  or keep `SEI` in place.
