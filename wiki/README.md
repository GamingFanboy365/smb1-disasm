# Wiki articles

MediaWiki wikitext about *Super Mario Bros.* (NES, 1985), written from this
project's own findings. Each article covers the subject **as it is in this
game only**.

Most subjects have two pages:

- **General**: what a player would want to know (what it is, how it
  behaves, points, where it shows up).
- **Technical**: how the program does it, with enemy ids, RAM addresses,
  routine names and tables. The names match `annotations/` and the
  generated `build/prg.s`.

## Files

`pages/<Title>.wiki` holds one page. A `__` in the file name stands for
`/` in the page title, so `pages/Goomba__Technical.wiki` is the subpage
`Goomba/Technical`. Spaces in titles are written as `_`.

To import, create each page under its title and paste the file's content,
or use your wiki's import tools with the same mapping.

## Level pages

The `World_N-N` pages are generated: `make wiki` (or
`python3 tools/wiki_levels.py baserom.nes`) counts each level's objects and
enemies from your ROM and rewrites them. Edit the generator, not the pages.

## Sources

Everything on the technical pages, and the game facts on the general
pages, can be checked against the disassembly in this repository. The
one exception is the `History` page, which gives release dates and
credits from Nintendo's public record; those cannot be checked in the
program and are marked as such.

The articles are CC0 like the rest of the repository. They contain no
graphics, music or data from the game.
