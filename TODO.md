# To do

## Retail annotation

Every subroutine, entry point, data table and RAM address the code uses
now has a name (see the progress table in the README). Still open:

- Two area object indexes whose purpose isn't clear yet: $15 (metatile
  $6D) and $1F (metatiles $6B/$6C)
- `$0728` (an area start page copy used by the loop/pointer objects) and
  the per-slot meaning of a few reused enemy bytes
- Local branch labels (`loc_XXXX`) inside routines are left unnamed on
  purpose; name them where it helps reading
- More block comments on the larger routines: player physics, the area
  parser, enemy drawing, the sound engine
- Title screen demo input data and the ending sequence in more detail

## Other releases

For each one: line its SMB1 program up against retail and record the
differences as annotations checked in the code. Only the SMB1 part of a
multicart is in scope; the other games on those carts are side notes at most.

| Release | SHA-1 (file minus any 16-byte header) | Status |
|---------|------------------------------------------|--------|
| Super Mario Bros. (Europe) | `0c4992fc08d2278697339d3b48066e7b5f943598` | already NROM |
| Super Mario Bros. (Famicom Disk System, Japan) | `383ad8e3890a95de9595f0a6087648f51177da13` | NROM conversion to do |
| Super Mario Bros. + Duck Hunt (USA) | `36e695ba6cacc8a5098fb67d9c1f8e6828d6c2c6` | extracts to retail |
| Super Mario Bros. + Duck Hunt + World Class Track Meet (USA) | `0bdf3689d35efd001ff65229ec871f15da80b20b` | extracts to retail |
| Super Mario Bros. + Duck Hunt + World Class Track Meet (USA) (Rev 1) | `63cee1a049bf11967202fb6f903884a561b01d3c` | extracts to retail |
| Nintendo World Championships 1990 (USA) | `977286fdc76c34a618e2a2d0270641bc36cfe89c` | extracts to NROM |
| Super Mario Bros. 25th Anniversary (Australia, Virtual Console) | `25b322a4be1c982f3b433857fef495f28e46927b` | already NROM |
| Game & Watch: Super Mario Bros. (2020) | not yet available | |

Tooling still needed:

- FDS to NROM: disassemble the disk program, label its pointer tables and
  reassemble it at `$8000` (see docs/fds.md)
- Address-mapped annotations per release, so retail names carry over
- Generating disassemblies of the non-retail releases

## Wiki articles (later, once there is enough material)

Articles generated from this project's own findings, in MediaWiki wikitext,
covering SMB1 and its releases. Two tiers per topic, e.g. per enemy:

- **Technical:** ids, RAM, routines, tables and behaviour, with addresses
- **General:** what a player would look up in a game wiki: appearance,
  behaviour, points, where it shows up

Everything stated must be checkable against the code here, and articles
point only into this project.
