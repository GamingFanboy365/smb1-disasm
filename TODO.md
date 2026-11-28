# To do

## Retail annotation

- Area/level data format and the area pointer tables
- Sound engine and music data
- Remaining enemy behaviour routines
- Player physics routines beyond the speed and gravity tables

## Other releases

Support for these is planned. For each one: recognise the dump, line its
SMB1 program up against retail, and record the differences as annotations
verified in the code. Only the SMB1 part of a multicart is in scope; the
other games on those carts are side notes at most.

| Release | SHA-1 (file minus any 16-byte header) |
|---------|------------------------------------------------------|
| Super Mario Bros. (Europe) | `0c4992fc08d2278697339d3b48066e7b5f943598` |
| Super Mario Bros. (Famicom Disk System, Japan) | `383ad8e3890a95de9595f0a6087648f51177da13` |
| Super Mario Bros. + Duck Hunt (USA) | `36e695ba6cacc8a5098fb67d9c1f8e6828d6c2c6` |
| Super Mario Bros. + Duck Hunt + World Class Track Meet (USA) | `0bdf3689d35efd001ff65229ec871f15da80b20b` |
| Super Mario Bros. + Duck Hunt + World Class Track Meet (USA) (Rev 1) | `63cee1a049bf11967202fb6f903884a561b01d3c` |
| Nintendo World Championships 1990 (USA) | `977286fdc76c34a618e2a2d0270641bc36cfe89c` |
| Super Mario Bros. 25th Anniversary (Australia, Virtual Console) | `25b322a4be1c982f3b433857fef495f28e46927b` |
| Game & Watch: Super Mario Bros. (2020) | not yet available |

Tooling needed first:

- Disassembling a bank out of a larger multicart image (mapper 1, 66, 105)
- Loading FDS disk images (program files at `$6000`-`$DFFF`)
- Address-mapped annotations per release, so retail names carry over
