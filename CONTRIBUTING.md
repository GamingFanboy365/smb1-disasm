# Contributing

Thanks for helping. Because the project is CC0, every contribution has to be
something you can dedicate to the public domain.

## Ground rules

1. **No Nintendo material.** Don't commit ROMs, generated `build/` output,
   CHR/graphics, extracted music or level data, or hex dumps or `.byte` runs
   copied from the ROM. Short facts like an address, an opcode you are
   discussing, or a hash are fine.
2. **Write your own names and comments.** Other SMB disassemblies and wikis
   have their own authors and licenses. Don't paste their labels or comment
   text into `annotations/`. Read the generated code, work out what it does,
   and describe it in your own words.
3. **Name only what you've verified.** An unnamed `sub_XXXX` is better than
   a confident wrong name. If you're unsure, say so in a `note`.
4. **Keep the round trip exact.** `make` must still end with `OK: ...
   byte-identical`, and `make test` must pass.
5. **You agree your contribution is released under CC0 1.0**, the same as
   the rest of the repository.

## Workflow

```bash
make
```

Read `build/prg.s`, edit `annotations/*.txt`, then run `make` again. The
generated source is only for reading. Never edit it, because your changes
would be overwritten and it must not be committed anyway.

Annotation files are grouped by topic (`10-hardware`, `20-ram`,
`30-system`, ...). Add a new numbered file when you start a new subsystem
such as the sound engine, enemy logic or the area parser.
