# smb1-disasm

An annotated disassembly of *Super Mario Bros.* (NES, 1985). The repository
holds no game code. You bring your own ROM, and the tools here turn it into
commented assembly source that rebuilds a byte-identical ROM.

## What's in this repository, and what isn't

This project is released under [CC0 1.0](LICENSE). CC0 can only give away
rights the contributors actually hold, so the repository is laid out to
contain **only original work by its contributors**:

| In the repository (CC0)                         | Never in the repository                  |
|-------------------------------------------------|------------------------------------------|
| `tools/`: the disassembler/generator            | The ROM image, in whole or in part       |
| `annotations/`: our labels, comments and notes  | Generated assembly (`build/prg.s`)       |
| `src/`: iNES header, CHR include, linker config | Graphics (CHR), music, level data        |
| `tests/`: ROM-free self-tests                   | Rebuilt ROMs                             |
| Docs, Makefile, CI                              | Labels/comments copied from other disassemblies |

The program code, graphics, sound and level data of *Super Mario Bros.* are
copyrighted by Nintendo, and this license does not cover them. When you run
the tools, the generated source, which does contain the game's program, is
written to `build/` on your own machine. Both `build/` and `*.nes` are
git-ignored. Don't commit or distribute them.

*Super Mario Bros.*, *Mario* and *Nintendo* are trademarks of Nintendo. This
project is not affiliated with or endorsed by Nintendo. Per section 4(a) of
CC0, no trademark rights are involved in the dedication either way.

This is a description of how the project is organised, not legal advice. You
are responsible for obtaining your ROM lawfully, e.g. by dumping a cartridge
you own.

## Building

Requirements: Python 3.8+, GNU make, and [cc65](https://cc65.github.io/)
(`ca65`/`ld65`; `apt install cc65`, `brew install cc65`).

```bash
cp /path/to/your/smb1.nes baserom.nes
```

```bash
make
```

`make` generates `build/prg.s` and `build/chr.bin` from your ROM, assembles
them and checks that `build/smb1.nes` is byte-identical to the input. A
successful build ends with:

```
OK: PRG+CHR of build/smb1.nes is byte-identical to baserom.nes
OK: whole file is byte-identical, header included
```

`make ROM=path/to/file.nes` uses a ROM from elsewhere. `make test` runs
the ROM-free self-test.

### Supported dump

The annotations are tied to addresses, so the generator checks the SHA-1 of
the PRG+CHR data (the 16-byte header and any trailing bytes are ignored) and
refuses images it doesn't know:

| SHA-1 (PRG+CHR)                            | Notes |
|--------------------------------------------|-------|
| `facee9c577a5262dbe33ac4930bb0b58c8c037f7` | **Super Mario Bros. (World)**, retail. No-Intro, CRC32 `D445F698`. Recommended. |
| `90ab184a2320d10c594d786bf7ce83f040d0fa9b` | Same game with one byte patched: `$8E7E` is `RTS` instead of `PHA`, which disables Start/Select edge detection. Not retail. |

Only PRG+CHR has to match. With the retail dump the whole file, header
included, comes out identical. Other dumps may use an older iNES 1.0 header,
which `make` reports but doesn't treat as a failure. `--allow-unknown`
skips the hash check for experiments, but expect labels to land in the wrong
places.

## How the disassembly is produced

`tools/disasm.py` traces code recursively from the NMI and reset vectors.
It follows branches, jumps and subroutine calls, and it understands the game's
`JumpEngine` dispatcher at `$8E04`, which reads a table of code pointers
placed inline after each `JSR`. Whatever it can't reach is emitted as data.
Some details:

- Absolute-mode operands below `$0100` get an `a:` prefix, so ca65 keeps the
  original 3-byte encoding.
- Overlapping instructions, such as the `BIT $xxxx` opcode used to skip the
  next two bytes, are emitted as a `.byte` followed by the hidden instruction.
- References into the middle of an instruction are written as `label+n`.

The result reassembles exactly. `tests/selftest.py` checks this on
synthetic random ROMs too, so the tool is tested without the game.

## Annotating

All of the human-readable understanding lives in `annotations/*.txt`.
Edit those files, run `make`, and read `build/prg.s`. One directive per
line:

```
label      <addr> <Name> [; comment]   name a ROM, RAM or register address
note       <addr> <text>                block comment above an address
comment    <addr> <text>                end-of-line comment
code       <addr>                       extra trace entry point
data       <start> <end>                force a range to be data
words      <start> <end>                emit a range as .word pointers
jumpengine <addr>                       a JSR to here is followed by a pointer table
jumptable  <jsr-addr> <count>           pin one table's entry count
```

Unnamed addresses get placeholder names: `sub_XXXX` for subroutines,
`loc_XXXX` for code, `dat_XXXX` for data. The current pass covers the
reset/NMI frame loop, the game-mode dispatcher, controller reading, the VRAM
upload routine and core RAM variables. Everything else is open.

See [CONTRIBUTING.md](CONTRIBUTING.md) before sending changes.
