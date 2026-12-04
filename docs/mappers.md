# Boards, mappers and the NROM conversion

*Super Mario Bros.* shipped on several boards. `tools/byor.py` takes the game
out of any of them and writes it for **NROM-256**, the board of the retail
cartridge. This page explains each board and why NROM is the target.

## Why NROM

- **It is what the game was written for.** The program assumes a fixed 32K at
  `$8000-$FFFF` and fixed graphics. Nothing in it switches banks.
- **Everything runs it.** Mapper 0 is the first mapper any emulator, flash
  cart or FPGA core supports. The multicart and competition boards are far
  less widely supported.
- **It makes this disassembly usable.** The multicart versions extract to the
  exact retail image, so `make` works for anyone who owns only a multicart.

## NROM-256 (mapper 0): retail

| CPU / PPU range | Contents |
|---|---|
| `$8000-$FFFF` | 32K PRG ROM, fixed |
| PPU `$0000-$1FFF` | 8K CHR ROM, fixed |

The board has no registers. Nametable mirroring is fixed by the board; this
game uses vertical mirroring (two screens side by side, for horizontal
scrolling).

## GxROM (mapper 66): Super Mario Bros. + Duck Hunt

64K PRG and 16K CHR, in two halves: SMB1 is PRG bank 0 with CHR bank 0, and
the menu and *Duck Hunt* are bank 1. A single register is written anywhere
in `$8000-$FFFF`: bits 5-4 pick the 32K PRG bank, bits 1-0 the 8K CHR bank.

The register sits on the same addresses as the ROM, and the ROM drives the
data bus during the write (a *bus conflict*). A write only works reliably
if it stores the same value the ROM holds at that address. The patched
reset code handles this neatly:

```
$8000  SEI
$8001  LDA #$11        ; menu banks: PRG 1, CHR 1
$8003  STA $8002       ; $8002 is the operand above, which holds $11
$8006  JMP $8000       ; never runs: the next fetch already comes from bank 1
```

Bank 1 has its own code at `$8006`, so the CPU carries straight on into the
menu.

To extract SMB1, `byor.py` puts back the usual start-up instructions at
`$8001`. It also undoes a graphics change: background tile `$43` was redrawn
as a ® for the menu, and the title screen switched from tile `$43` to
`$BB`, an identical copy of the original. Copying `$BB` back over `$43` and
restoring that one title byte gives the retail graphics.

## MMC1 (mapper 1): Super Mario Bros. + Duck Hunt + World Class Track Meet

128K PRG and 64K CHR. SMB1's 32K sits at PRG offset `$8000` and its graphics
at CHR offset `$8000`. The MMC1 takes its settings through a serial port of
five writes. A write with bit 7 set resets that port and also sets the PRG
mode that fixes the **last** 16K bank at `$C000-$FFFF`.

The cart points the reset vector at `$F2CA`, where the retail game has six
unused `$FF` bytes:

```
$F2CA  SEI
$F2CB  INC $F2CB       ; operand byte is $EE: bit 7 set
```

`INC` is a read-modify-write instruction: it writes the old value (`$EE`)
back before the new one (`$EF`), and both have bit 7 set, so the MMC1
resets. The last bank, which holds the menu, appears at `$C000`, and the
next fetch at `$F2CE` lands on the menu's `JMP $E037`. Both revisions of the
cart have the same SMB1 data. Extraction restores the six `$FF` bytes and
the reset vector `$8000`.

## NES-EVENT (mapper 105): Nintendo World Championships 1990

256K PRG and no CHR ROM: the board uses 8K of CHR RAM, so SMB1's graphics are
kept as PRG data at offset `$1A000` and copied to the PPU at run time. The
SMB1 program is the 32K at PRG offset `$8000`. The board also has RAM at
`$6000`, where the cart's competition controller runs.

This SMB1 is the competition edition, and the conversion keeps it that way.
Only its links to the controller are changed:

| Address | On the cart | After conversion |
|---|---|---|
| `$8000` | `CLI`, so the board's IRQs are taken | `SEI`, as in retail |
| `$81A2` | `JMP $6000` after the 50-coin freeze | `JMP $8000`, back to its title |
| `$9241` | `JMP $6000` at game over | `JMP $8000` |
| `$FFFE` | IRQ vector `$6010` (cart RAM) | `$8181`, the `RTI` that ends NMI |

The `STA $6004` before each exit tells the real cart's controller which way
the game ended. On NROM nothing is there, so the writes are harmless and
are left in.

The resulting image is a known dump for `tools/disasm.py`: its own
annotations are in `annotations/nwc/`, with the competition changes described
in `90-nwc.txt`.

## Famicom Disk System

The disk version needs more than a patch. It is the same program relocated
to `$6000-$DFFF` with a slightly different layout, so `byor.py` disassembles
it with `annotations/fds/` and reassembles it at `$8000` rather than
copying bytes. See [fds.md](fds.md) for the disk format, the BIOS, what the
game uses of it and the conversion.

## Releases already on NROM

The European cartridge and the 25th Anniversary Virtual Console image are
already NROM. `byor.py` copies them unchanged, header included, because
their header marks PAL timing.
